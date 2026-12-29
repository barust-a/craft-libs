//! The strips of an exported TIFF: compressed in parallel on native targets, written in order.

use super::encode::{Output, no_room, try_with_capacity};
use super::{SampleType, Tag, TiffColorType, TiffCompression, TiffKind, TiffValue, io};
use std::io::Write;
use tiff::encoder::compression::{CompressionAlgorithm, Deflate, DeflateLevel, Packbits};
use tiff::encoder::{DirectoryEncoder, Predictor};
use tiff::tags::CompressionMethod;

/// The bytes of a strip, before compression, rounded up to whole rows.
const STRIP_BYTES: usize = 1_000_000;

/// How many pieces each worker compresses before they are written: about 4 MB of samples.
#[cfg(not(target_arch = "wasm32"))]
const PIECES_PER_WORKER: usize = 4;

/// The LZW encoder's buffer: its default of 16 MiB would be held by each worker.
const LZW_BUFFER: usize = 1 << 16;

/// How the samples of a file are stored.
#[derive(Clone, Copy)]
pub(super) struct Coding {
    compression: TiffCompression,
    predictor: Predictor,
}

impl Coding {
    pub(super) fn new(compression: TiffCompression, sample: SampleType) -> Self {
        let differences = !sample.is_float() && matches!(compression, TiffCompression::Lzw | TiffCompression::Deflate);
        Coding { compression, predictor: if differences { Predictor::Horizontal } else { Predictor::None } }
    }

    /// Writes the tags that say how the strips of `row_bytes` rows are stored.
    pub(super) fn write_tags<K: TiffKind>(self, d: &mut DirectoryEncoder<'_, &mut Output, K>, row_bytes: usize) -> tiff::TiffResult<()> {
        let method = match self.compression {
            TiffCompression::None => CompressionMethod::None,
            TiffCompression::Lzw => CompressionMethod::LZW,
            TiffCompression::Deflate => CompressionMethod::Deflate,
            TiffCompression::PackBits => CompressionMethod::PackBits,
        };
        d.write_tag(Tag::Compression, method.to_u16())?;
        d.write_tag(Tag::Predictor, self.predictor.to_u16())?;
        d.write_tag(Tag::RowsPerStrip, u32::try_from(self.rows_per_strip(row_bytes))?)
    }

    fn rows_per_strip(self, row_bytes: usize) -> usize {
        match self.compression {
            // PackBits compresses each row by itself (TIFF 6.0, section 9).
            TiffCompression::PackBits => 1,
            _ => STRIP_BYTES.div_ceil(row_bytes.max(1)),
        }
    }

    /// Compresses `strip`, rows of `row` samples, to the end of `out`; gives its size there.
    fn compress<C: TiffColorType>(self, strip: &[C::Inner], row: usize, out: &mut Output) -> io::Result<usize>
    where
        [C::Inner]: TiffValue,
    {
        let differences = match self.predictor {
            Predictor::Horizontal => Some(horizontal_differences::<C>(strip, row)?),
            _ => None,
        };
        let bytes = differences.as_deref().unwrap_or(strip).data();
        let start = out.len();
        let written = match self.compression {
            TiffCompression::None => out.write_all(&bytes).map(|()| bytes.len() as u64),
            TiffCompression::Lzw => write_lzw(&bytes, out),
            TiffCompression::Deflate => Deflate::with_level(DeflateLevel::Balanced).write_to(out, &bytes),
            TiffCompression::PackBits => Packbits.write_to(out, &bytes),
        }?;
        // The PackBits writer drops the error of its last write.
        let size = out.len() - start;
        if size as u64 == written { Ok(size) } else { Err(no_room()) }
    }
}

fn horizontal_differences<C: TiffColorType>(strip: &[C::Inner], row: usize) -> io::Result<Vec<C::Inner>> {
    let mut out = try_with_capacity(strip.len())?;
    strip.chunks_exact(row).for_each(|r| C::horizontal_predict(r, &mut out));
    Ok(out)
}

fn write_lzw(bytes: &[u8], out: &mut Output) -> io::Result<u64> {
    let mut encoder = weezl::encode::Encoder::with_tiff_size_switch(weezl::BitOrder::Msb, 8);
    let mut stream = encoder.into_stream(out);
    stream.set_buffer_size(LZW_BUFFER);
    let result = stream.encode_all(bytes);
    result.status.map(|()| result.bytes_written as u64)
}

/// Strips next to each other, compressed by one worker.
struct Piece {
    bytes: Vec<u8>,
    /// The size of each strip in `bytes`.
    sizes: Vec<usize>,
}

/// How a picture is cut, in samples.
#[derive(Clone, Copy)]
struct Cut {
    row: usize,
    strip: usize,
    /// One strip, or as many as make up [`STRIP_BYTES`] where a strip is a single row.
    piece: usize,
}

impl Cut {
    fn new(coding: Coding, row: usize, sample_bytes: usize) -> Self {
        let strip = row * coding.rows_per_strip(row * sample_bytes);
        Cut { row, strip, piece: strip * (STRIP_BYTES / (strip * sample_bytes)).max(1) }
    }

    fn compress<C: TiffColorType>(self, samples: &[C::Inner], coding: Coding) -> io::Result<Piece>
    where
        [C::Inner]: TiffValue,
    {
        let mut out = Output::default();
        let mut sizes = try_with_capacity(samples.len().div_ceil(self.strip))?;
        for strip in samples.chunks(self.strip) {
            sizes.push(coding.compress::<C>(strip, self.row, &mut out)?);
        }
        Ok(Piece { bytes: out.into_bytes(), sizes })
    }

    /// The compressed pieces of `batch`, in order.
    fn compress_batch<C: TiffColorType>(self, batch: &[C::Inner], coding: Coding) -> io::Result<Vec<Piece>>
    where
        C::Inner: Sync,
        [C::Inner]: TiffValue,
    {
        #[cfg(not(target_arch = "wasm32"))]
        if batch.len() > self.piece {
            use rayon::prelude::*;
            return batch.par_chunks(self.piece).map(|samples| self.compress::<C>(samples, coding)).collect();
        }
        batch.chunks(self.piece).map(|samples| self.compress::<C>(samples, coding)).collect()
    }
}

/// How many pieces are compressed before they are written.
fn pieces_at_once() -> usize {
    #[cfg(not(target_arch = "wasm32"))]
    return PIECES_PER_WORKER * rayon::current_num_threads();
    #[cfg(target_arch = "wasm32")]
    return 1;
}

/// Writes `data`, rows of `row` samples, and the tags that say what its samples are and where its
/// strips are.
pub(super) fn write<C, K>(d: &mut DirectoryEncoder<'_, &mut Output, K>, data: &[C::Inner], row: usize, coding: Coding) -> tiff::TiffResult<()>
where
    C: TiffColorType,
    C::Inner: Sync,
    [C::Inner]: TiffValue,
    K: TiffKind,
{
    let cut = Cut::new(coding, row, size_of::<C::Inner>());
    let count = data.len().div_ceil(cut.strip);
    let (mut offsets, mut sizes) = (try_with_capacity(count)?, try_with_capacity(count)?);
    let mut push = |offset: u64, size: usize| -> tiff::TiffResult<()> {
        offsets.push(K::convert_offset(offset)?);
        sizes.push(K::OffsetType::try_from(size)?);
        Ok(())
    };
    if matches!(coding.compression, TiffCompression::None) {
        for strip in data.chunks(cut.strip) {
            push(d.write_data(strip)?, size_of_val(strip))?;
        }
    } else {
        // A picture of one piece needs no worker.
        let at_once = if data.len() > cut.piece { pieces_at_once() } else { 1 };
        for batch in data.chunks(cut.piece * at_once) {
            for piece in cut.compress_batch::<C>(batch, coding)? {
                let mut offset = d.write_data(piece.bytes.as_slice())?;
                for size in piece.sizes {
                    push(offset, size)?;
                    offset += size as u64;
                }
            }
        }
    }
    d.write_tag(Tag::BitsPerSample, C::BITS_PER_SAMPLE)?;
    d.write_tag(Tag::SampleFormat, C::SAMPLE_FORMAT)?;
    d.write_tag(Tag::StripOffsets, K::convert_slice(&offsets))?;
    d.write_tag(Tag::StripByteCounts, K::convert_slice(&sizes))
}

#[cfg(test)]
mod tests {
    use super::super::colortype::Gray16;
    use super::*;
    use crate::options::refusal;

    /// The workers' own buffers: each one can be refused, and none is lost without an error.
    #[test]
    fn a_strip_without_memory_is_an_error() {
        let samples: Vec<u16> = (0..60_000u32).map(|i| ((i * i) >> 7) as u16).collect();
        for compression in [TiffCompression::Lzw, TiffCompression::Deflate, TiffCompression::PackBits] {
            let coding = Coding::new(compression, SampleType::U16);
            let cut = Cut::new(coding, 300, 2);
            let compress = || cut.compress::<Gray16>(&samples, coding);
            let whole = compress().unwrap();
            assert_eq!(whole.sizes.iter().sum::<usize>(), whole.bytes.len(), "{compression:?}");
            let refused = (0..).map_while(|allowed| refusal::after(allowed, compress).err()).map(|e| e.kind()).collect::<Vec<_>>();
            assert!(refused.len() > 2 && refused.iter().all(|&k| k == io::ErrorKind::OutOfMemory), "{compression:?}: {refused:?}");
        }
    }
}
