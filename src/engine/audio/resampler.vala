/*
 * Solas: Real-Time WebRTC Media Engine
 * Linear Audio Sample Rate Resampler and Format Converter
 */

using Solas.Core;

namespace Solas.Engine.Audio {

    public class AudioResampler : Object {
        public uint32 input_rate { get; set; }
        public uint32 output_rate { get; set; }
        public int channels { get; set; }

        public AudioResampler(uint32 in_rate = 48000, uint32 out_rate = 48000, int channels = 1) {
            this.input_rate = in_rate;
            this.output_rate = out_rate;
            this.channels = channels;
        }

        /**
         * Resamples signed 16-bit PCM samples from input_rate to output_rate using linear interpolation.
         */
        public int16[] resample(int16[] input) {
            if (this.channels <= 0 || this.input_rate == 0 || this.output_rate == 0 ||
                input.length % this.channels != 0) {
                return new int16[0];
            }
            if (this.input_rate == this.output_rate || input.length == 0) {
                int16[] copy = new int16[input.length];
                for (size_t i = 0; i < input.length; i++) copy[i] = input[i];
                return copy;
            }

            // The input is interleaved PCM. Advance in frames, never blend
            // samples from different channels, and keep output frame-aligned.
            int frames = input.length / this.channels;
            uint64 out_frames_wide = ((uint64) frames * this.output_rate) / this.input_rate;
            if (out_frames_wide > (uint64) (int.MAX / this.channels)) {
                return new int16[0];
            }
            int out_frames = (int) out_frames_wide;
            int16[] output = new int16[out_frames * this.channels];

            for (int i = 0; i < out_frames; i++) {
                uint64 position = (uint64) i * this.input_rate;
                int frame0 = (int) (position / this.output_rate);
                int frame1 = int.min(frame0 + 1, frames - 1);
                int64 remainder = (int64) (position % this.output_rate);
                int64 denominator = (int64) this.output_rate;
                for (int channel = 0; channel < this.channels; channel++) {
                    int idx0 = frame0 * this.channels + channel;
                    int idx1 = frame1 * this.channels + channel;
                    // Both weighted products and their sum fit in int64
                    // for 16-bit samples and any uint32 sample rate.
                    // Divide only once, truncating the exact rational toward zero.
                    int64 numerator = (int64) input[idx0] * (denominator - remainder)
                                    + (int64) input[idx1] * remainder;
                    output[i * this.channels + channel] = (int16) (numerator / denominator);
                }
            }

            return output;
        }
    }
}
