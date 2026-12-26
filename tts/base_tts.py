from threading import Thread
import queue
from queue import Queue
from io import BytesIO
from enum import Enum

import numpy as np

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from avatars.base_avatar import BaseAvatar

from utils.logger import logger
from utils.request_timing import log_timing

class State(Enum):
    RUNNING = 0
    PAUSE = 1

class BaseTTS:
    def __init__(self, opt, parent: "BaseAvatar"):
        self.opt = opt
        self.parent = parent

        #self.fps = opt.fps # 20 ms per frame
        self.sample_rate = 16000
        self.chunk = self.sample_rate // (opt.fps*2) # 320 samples per chunk (20ms * 16000 / 1000)
        self.input_stream = BytesIO()

        self.msgqueue = Queue()
        self.state = State.RUNNING

    def flush_talk(self):
        self.msgqueue.queue.clear()
        self.state = State.PAUSE

    def put_msg_txt(self, msg: str, datainfo: dict = {}): 
        if len(msg) > 0:
            log_timing(datainfo, 'tts_queued')
            self.msgqueue.put((msg, datainfo))

    def gesture_metadata(self, metadata, samples):
        """Fit complete gestures to the quiet gaps of this particular utterance."""
        if not metadata.get('_gesture'):
            return metadata
        count = (len(samples) + self.chunk - 1) // self.chunk
        # One movement per ~3.4 s. Only adjust the cut within 450 ms of
        # its nominal boundary so adjacent gestures keep a natural tempo.
        parts = max(1, round(count / 170))
        if parts == 1:
            return metadata
        pcm = np.asarray(samples[:(len(samples) // self.chunk) * self.chunk])
        energy = np.abs(pcm.reshape(-1, self.chunk)).mean(axis=1)
        smooth = np.convolve(energy, np.ones(5) / 5, mode="same")
        breaks = [0]
        for part in range(1, parts):
            center = round(count * part / parts)
            offsets = np.arange(-22, 23)
            costs = smooth[center + offsets] + .35 * energy.mean() * (offsets / 22) ** 2
            breaks.append(int(center + offsets[costs.argmin()]))
        return dict(metadata, _gesture_breaks=(*breaks, count))

    def chunk_metadata(self, metadata, offset, samples):
        event = dict(metadata)
        if '_gesture' in event:
            event['_gesture_timing'] = (offset // self.chunk, (samples + self.chunk - 1) // self.chunk)
        return event

    def render(self, quit_event):
        process_thread = Thread(target=self.process_tts, args=(quit_event,))
        process_thread.start()
    
    def process_tts(self, quit_event):        
        while not quit_event.is_set():
            try:
                msg: tuple[str, dict] = self.msgqueue.get(block=True, timeout=1)
                self.state = State.RUNNING
            except queue.Empty:
                continue
            self.txt_to_audio(msg)
        self.stop_tts()
        logger.info('ttsreal thread stop')
    
    def txt_to_audio(self, msg: tuple[str, dict]):
        pass

    def stop_tts(self):
        pass
