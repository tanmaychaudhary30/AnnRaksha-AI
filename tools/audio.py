"""Pure bounded WAV validation for microphone recordings."""
import io
import wave


class InvalidRecordingError(ValueError):
    pass


MAX_AUDIO_SECONDS = 60
MAX_AUDIO_BYTES = 2 * 1024 * 1024


def checked_wav(data: bytes) -> bytes:
    """Accept only bounded, complete 16 kHz mono PCM microphone recordings."""
    if not isinstance(data, bytes) or not data or len(data) > MAX_AUDIO_BYTES:
        raise InvalidRecordingError("Record up to 60 seconds (2 MB maximum).")
    try:
        with wave.open(io.BytesIO(data), "rb") as wav:
            frames = wav.getnframes()
            if (wav.getnchannels() != 1 or wav.getframerate() != 16000 or
                    wav.getsampwidth() != 2 or not 0 < frames <= 16000 * MAX_AUDIO_SECONDS):
                raise ValueError
            if len(wav.readframes(frames)) != frames * 2:
                raise ValueError
    except (wave.Error, EOFError, ValueError, OSError):
        raise InvalidRecordingError("Use a valid microphone recording of up to 60 seconds.") from None
    return data
