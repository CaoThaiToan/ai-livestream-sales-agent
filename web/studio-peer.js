const START_TIMEOUT_MS = 30000;
const CONNECTION_ERROR = 'Không thể kết nối avatar. Kiểm tra máy chủ rồi thử lại.';
class PeerError extends Error {}

async function negotiate(pc, signal, presenter) {
    pc.addTransceiver('audio', {direction: 'recvonly'});
    pc.addTransceiver('video', {direction: 'recvonly'});
    await pc.setLocalDescription(await pc.createOffer());
    // /offer makes a single exchange, so include all local candidates.
    if (pc.iceGatheringState !== 'complete') {
        await new Promise(resolve => {
            const gathered = () => {
                if (pc.iceGatheringState === 'complete') {
                    pc.removeEventListener('icegatheringstatechange', gathered);
                    resolve();
                }
            };
            pc.addEventListener('icegatheringstatechange', gathered, {signal});
        });
    }
    signal.throwIfAborted();
    const {sdp, type} = pc.localDescription;
    const response = await fetch('/offer', {
        method: 'POST', signal,
        headers: {'Content-Type': 'application/json', 'X-KOL-Studio': '1'},
        body: JSON.stringify({sdp, type, presenter}),
    });
    if (!response.ok) throw new PeerError(CONNECTION_ERROR);
    const answer = await response.json();
    if (answer.code === -1) {
        throw new PeerError('Máy chủ đã đủ số phiên avatar. Hãy đóng phiên cũ rồi thử lại.');
    }
    const sid = answer.sessionid;
    if (typeof sid !== 'string' || !sid.trim() || sid === '0' || sid.length > 128 ||
        answer.type !== 'answer' || typeof answer.sdp !== 'string') {
        throw new PeerError(CONNECTION_ERROR);
    }
    signal.throwIfAborted();
    await pc.setRemoteDescription({type: answer.type, sdp: answer.sdp});
    return sid;
}

export class StudioPeer {
    constructor(video, onConnectionState) {
        this.video = video;
        this.onConnectionState = onConnectionState;
        this.current = null;
    }

    async start(presenter) {
        this.close();
        if (!window.RTCPeerConnection || !window.MediaStream) {
            throw new PeerError('Trình duyệt chưa hỗ trợ WebRTC. Hãy mở bằng Chrome hoặc Firefox.');
        }
        const controller = new AbortController();
        const {signal} = controller;
        const timer = setTimeout(() => {
            controller.abort(new PeerError('Kết nối avatar quá lâu. Hãy thử mở lại phiên.'));
        }, START_TIMEOUT_MS);
        try {
            const pc = new RTCPeerConnection({iceServers: []});
            const stream = new MediaStream();
            this.current = {pc, stream, controller};
            this.video.playsInline = true;
            this.video.srcObject = stream;
            pc.addEventListener('track', ({track}) => stream.addTrack(track), {signal});
            const connected = new Promise(resolve => {
                pc.addEventListener('connectionstatechange', () => {
                    const state = pc.connectionState;
                    if (state === 'connected') resolve();
                    else if (state === 'failed' || state === 'closed') this.close();
                    else if (state !== 'disconnected') return;
                    this.onConnectionState?.(state);
                }, {signal});
            });
            const cancelled = new Promise((_, reject) => {
                signal.addEventListener('abort', () => reject(signal.reason), {once: true});
            });
            const [sid] = await Promise.race([
                Promise.all([negotiate(pc, signal, presenter), connected]), cancelled,
            ]);
            signal.throwIfAborted();
            // Browser autoplay policy can block sound after asynchronous setup.
            this.video.play().catch(error => {
                if (signal.aborted || error.name !== 'NotAllowedError' || this.video.muted) return;
                this.video.muted = true;
                this.video.play().catch(() => {});
            });
            return sid;
        } catch (error) {
            if (this.current?.controller === controller) this.close();
            if (error instanceof PeerError) throw error;
            throw new PeerError(CONNECTION_ERROR);
        } finally {
            clearTimeout(timer);
        }
    }

    close() {
        if (!this.current) return;
        const {pc, stream, controller} = this.current;
        this.current = null;
        controller.abort(new PeerError('Đã dừng kết nối avatar.'));
        pc.close();
        stream.getTracks().forEach(track => track.stop());
        this.video.pause();
        this.video.srcObject = null;
    }
}
