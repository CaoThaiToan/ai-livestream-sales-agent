import time
import asyncio
import numpy as np
import resampy
import soundfile as sf
import edge_tts
from io import BytesIO

from utils.logger import logger
from utils.request_timing import log_timing
from .base_tts import BaseTTS, State
from registry import register

@register("tts", "edgetts")
class EdgeTTS(BaseTTS):
    def txt_to_audio(self,msg:tuple[str, dict]):
        text,textevent = msg
        cancel_event = textevent.get('_cancel_event')
        error_callback = textevent.get('_on_speech_error')
        manual_error_callback = textevent.get('_on_manual_speech_error')

        def is_cancelled():
            return cancel_event is not None and cancel_event.is_set()

        def report_error(reason):
            callback = error_callback if callable(error_callback) else manual_error_callback
            if callable(callback) and not is_cancelled():
                try:
                    callback(reason)
                except Exception:
                    logger.exception('TTS speech error callback failed')

        # Each synthesis owns the buffer until its finally block clears it.
        self.input_stream.seek(0)
        self.input_stream.truncate()
        failure_reason = 'tts error'
        try:
            if is_cancelled():
                return
            voice = self.opt.REF_FILE or "zh-CN-YunxiaNeural"
            voicename = textevent.get('tts', {}).get('ref_file', voice)
            log_timing(textevent, 'tts_start')
            t = time.perf_counter()
            loop = asyncio.new_event_loop()
            try:
                completed = loop.run_until_complete(self.__main(voicename, text, textevent))
            finally:
                try:
                    loop.run_until_complete(loop.shutdown_asyncgens())
                finally:
                    loop.close()
            synthesis_time = time.perf_counter() - t
            logger.info(f'-------edge tts time:{synthesis_time:.4f}s')
            if is_cancelled() or self.state != State.RUNNING:
                return
            if self.input_stream.getbuffer().nbytes <= 0:
                log_timing(textevent, 'tts_no_audio', synthesis_time)
                logger.error('edgetts returned no audio')
                report_error('tts no audio' if completed else 'tts error')
                return
            log_timing(textevent, 'tts_done' if completed else 'tts_partial', synthesis_time)
            if not completed and callable(error_callback):
                report_error('tts partial')
                return

            failure_reason = 'tts decode error'
            decode_start = time.perf_counter()
            self.input_stream.seek(0)
            stream = self.__create_bytes_stream(self.input_stream)
            if is_cancelled() or self.state != State.RUNNING:
                return
            if stream.shape[0] == 0:
                log_timing(textevent, 'tts_no_audio')
                report_error('tts no audio')
                return
            log_timing(textevent, 'audio_ready', time.perf_counter() - decode_start)
            failure_reason = 'tts error'
            textevent = self.gesture_metadata(textevent, stream)
            for idx in range(0, stream.shape[0], self.chunk):
                if is_cancelled() or self.state != State.RUNNING:
                    return
                last = idx + self.chunk >= stream.shape[0]
                eventpoint = self.chunk_metadata(textevent, idx, len(stream))
                if last:
                    eventpoint.update(status='end', text=text)
                    if idx == 0:
                        eventpoint['audio_start'] = True
                elif idx == 0:
                    eventpoint.update(status='start', text=text)
                frame = stream[idx:idx + self.chunk]
                if frame.shape[0] < self.chunk:
                    frame = np.pad(frame, (0, self.chunk - frame.shape[0]))
                self.parent.put_audio_frame(frame, eventpoint)
                if idx == 0:
                    log_timing(textevent, 'first_audio_enqueued')
        except Exception:
            log_timing(textevent, 'tts_error')
            logger.exception('edgetts audio processing failed')
            report_error(failure_reason)
        finally:
            self.input_stream.seek(0)
            self.input_stream.truncate()

    def __create_bytes_stream(self,byte_stream):
        #byte_stream=BytesIO(buffer)
        stream, sample_rate = sf.read(byte_stream) # [T*sample_rate,] float64
        logger.info(f'[INFO]tts audio stream {sample_rate}: {stream.shape}')
        stream = stream.astype(np.float32)

        if stream.ndim > 1:
            logger.info(f'[WARN] audio has {stream.shape[1]} channels, only use the first.')
            stream = stream[:, 0]
    
        if sample_rate != self.sample_rate and stream.shape[0]>0:
            logger.info(f'[WARN] audio sample rate is {sample_rate}, resampling into {self.sample_rate}.')
            stream = resampy.resample(x=stream, sr_orig=sample_rate, sr_new=self.sample_rate)

        return stream
    
    async def __main(self,voicename: str, text: str, textevent: dict):
        try:
            cancel_event = textevent.get('_cancel_event')
            communicate = edge_tts.Communicate(text, voicename)

            #with open(OUTPUT_FILE, "wb") as file:
            first = True
            async for chunk in communicate.stream():
                if self.state != State.RUNNING or (cancel_event is not None and cancel_event.is_set()):
                    return False
                if first:
                    first = False
                if chunk["type"] == "audio" and self.state==State.RUNNING:
                    #self.push_audio(chunk["data"])
                    self.input_stream.write(chunk["data"])
                    #file.write(chunk["data"])
                elif chunk["type"] == "WordBoundary":
                    pass
            return True
        except Exception as e:
            log_timing(textevent, 'tts_error')
            logger.exception('edgetts')
            return False
