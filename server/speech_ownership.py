"""Request-bound manual speech ownership shared by HTTP and audio callbacks."""

import threading


class SpeechOwnership:
    def __init__(self):
        self._lock = threading.RLock()
        self._requests = {}
        self._untracked_manual = False
        self._closed = False

    def begin(self, request_id):
        with self._lock:
            if self._closed:
                raise RuntimeError('avatar session closed')
            cancel_event = threading.Event()
            self._requests[request_id] = cancel_event
        return {
            '_manual_request_id': request_id,
            '_cancel_event': cancel_event,
            '_on_manual_speech_end': self.finish,
            '_on_manual_speech_error': lambda reason: self.fail(request_id),
        }

    def finish(self, request_id):
        with self._lock:
            self._requests.pop(request_id, None)

    def fail(self, request_id):
        with self._lock:
            cancel_event = self._requests.pop(request_id, None)
            if cancel_event is not None:
                cancel_event.set()

    def cancel_pending(self):
        with self._lock:
            for cancel_event in self._requests.values():
                cancel_event.set()
            self._requests.clear()

    def mark_untracked_manual(self):
        # Custom audio has no request-bound end event. Keep the comment API out
        # of that session until reconnect rather than infer completion visually.
        with self._lock:
            self._untracked_manual = True

    def pending_reason(self):
        with self._lock:
            if self._closed:
                return 'avatar session closed'
            if self._untracked_manual:
                return 'manual audio mode is active; reconnect before submitting comments'
            if self._requests:
                return 'manual speech is pending'
            return ''

    def close(self):
        with self._lock:
            self._closed = True
            self.cancel_pending()


def speech_ownership(avatar):
    ownership = getattr(avatar, '_speech_ownership', None)
    if ownership is None:
        ownership = SpeechOwnership()
        avatar._speech_ownership = ownership
    return ownership
