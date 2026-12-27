// Capture micro -> PCM16 16kHz mono envoye au backend, et lecture des reponses
// audio PCM16 24kHz recues du backend (relais Gemini Live, voir
// backend/app/routers/voice.py + backend/app/services/voice_service.py).
//
// Pas de dependance externe : Web Audio API "brute" (ScriptProcessorNode).
// C'est une API depreciee au profit d'AudioWorklet, mais elle reste la plus
// simple a integrer sans fichier worklet separe, et elle est encore
// supportee partout — un compromis raisonnable pour ce projet.

const INPUT_SAMPLE_RATE = 16000;
const OUTPUT_SAMPLE_RATE = 24000;

/** @param {Float32Array} float32Array */
function floatTo16BitPCM(float32Array) {
	const out = new Int16Array(float32Array.length);
	for (let i = 0; i < float32Array.length; i++) {
		const s = Math.max(-1, Math.min(1, float32Array[i]));
		out[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
	}
	return out;
}

/**
 * @param {Float32Array} buffer
 * @param {number} inputSampleRate
 * @param {number} outputSampleRate
 */
function downsampleBuffer(buffer, inputSampleRate, outputSampleRate) {
	if (outputSampleRate === inputSampleRate) return buffer;
	const ratio = inputSampleRate / outputSampleRate;
	const newLength = Math.round(buffer.length / ratio);
	const result = new Float32Array(newLength);
	let offsetResult = 0;
	let offsetBuffer = 0;
	while (offsetResult < newLength) {
		const nextOffsetBuffer = Math.round((offsetResult + 1) * ratio);
		let accum = 0;
		let count = 0;
		for (let i = offsetBuffer; i < nextOffsetBuffer && i < buffer.length; i++) {
			accum += buffer[i];
			count++;
		}
		result[offsetResult] = count > 0 ? accum / count : 0;
		offsetResult++;
		offsetBuffer = nextOffsetBuffer;
	}
	return result;
}

/** @param {string} apiBaseUrl @param {string} sessionId */
export function wsUrlFor(apiBaseUrl, sessionId) {
	const url = new URL(`/ws/sessions/${sessionId}/voice`, apiBaseUrl);
	url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
	return url.toString();
}

/**
 * @typedef {{
 *   onStatus?: (state: string) => void,
 *   onTranscript?: (t: {role: string, text: string}) => void,
 *   onError?: (message: string) => void,
 *   onClose?: () => void,
 *   onVideoUnavailable?: () => void
 * }} VoiceHandlers
 */
export class VoiceInterview {
	/**
	 * @param {string} wsUrl
	 * @param {string | null} token Token de connexion, envoye en premier message (un
	 *   WebSocket natif ne peut pas envoyer de header Authorization).
	 * @param {VoiceHandlers} handlers
	 * @param {{video?: boolean}} [options] `video: true` (par defaut) demande aussi la
	 *   camera pour un retour visuel de toi-meme, cote navigateur uniquement — cette
	 *   image n'est jamais envoyee au backend ni a Gemini, seul l'audio l'est.
	 */
	constructor(wsUrl, token, handlers = {}, options = {}) {
		this.wsUrl = wsUrl;
		this.token = token;
		this.handlers = handlers;
		this.wantVideo = options.video !== false;
		/** @type {WebSocket | null} */
		this.ws = null;
		/** @type {AudioContext | null} */
		this.audioContext = null;
		/** @type {MediaStream | null} */
		this.mediaStream = null;
		/** @type {MediaStreamAudioSourceNode | null} */
		this.sourceNode = null;
		/** @type {ScriptProcessorNode | null} */
		this.processorNode = null;
		/** @type {AnalyserNode | null} */
		this.inputAnalyser = null;
		/** @type {AudioContext | null} */
		this.playbackContext = null;
		/** @type {AnalyserNode | null} */
		this.outputAnalyser = null;
		this.playbackTime = 0;
		/** @type {Set<AudioBufferSourceNode>} */
		this.playingSources = new Set();
		this.active = false;
		/** true apres stop() : l'utilisateur a raccroche. */
		this.stopped = false;
		/** true quand le recruteur a conclu l'entretien. */
		this.finished = false;
		/** true si la camera a bien pu etre ouverte (false si refusee/absente). */
		this.videoAvailable = false;
	}

	/** Se termine quand l'entretien vocal est pret ; echoue si la connexion est refusee. */
	async start() {
		// Le micro d'abord : s'il est refuse, aucune connexion ne reste ouverte.
		try {
			await this._startMic();
			if (this.stopped) throw new Error('Appel annule.');
			await this._connect();
		} catch (err) {
			this._stopMic();
			this.ws?.close();
			throw err;
		}
	}

	_connect() {
		return new Promise((resolve, reject) => {
			let ready = false;
			const ws = new WebSocket(this.wsUrl);
			this.ws = ws;
			ws.binaryType = 'arraybuffer';
			ws.onopen = () => ws.send(JSON.stringify({ type: 'auth', token: this.token }));
			ws.onmessage = (event) => {
				const payload = this._parseJson(event.data);
				if (!ready && payload?.type === 'error') {
					reject(new Error(payload.message));
					return;
				}
				if (!ready && payload?.type === 'status' && payload.state === 'ready') {
					ready = true;
					this.active = true; // l'audio du micro part a partir d'ici
					resolve(undefined);
				}
				if (payload) this._onPayload(payload);
				else if (typeof event.data !== 'string') this._playAudioChunk(event.data);
			};
			ws.onclose = async () => {
				this._stopMic();
				if (!ready) {
					reject(new Error('Impossible de se connecter au serveur vocal.'));
					return;
				}
				// Laisse le recruteur finir son au revoir avant de fermer l'ecran d'appel.
				if (this.finished && !this.stopped) await this._playbackEnd();
				this.playbackContext?.close().catch(() => {});
				this.playbackContext = null;
				this.outputAnalyser = null;
				this.handlers.onClose?.();
			};
		});
	}

	async _startMic() {
		const wantVideo = this.wantVideo;
		try {
			this.mediaStream = await navigator.mediaDevices.getUserMedia(
				wantVideo ? { audio: true, video: { width: 320, height: 240 } } : { audio: true }
			);
			this.videoAvailable = wantVideo && this.mediaStream.getVideoTracks().length > 0;
		} catch (err) {
			if (!wantVideo) throw err;
			// Camera refusee/absente : on ne bloque pas l'entretien pour autant, on
			// retombe sur de l'audio seul.
			this.handlers.onVideoUnavailable?.();
			this.mediaStream = await navigator.mediaDevices.getUserMedia({ audio: true });
			this.videoAvailable = false;
		}

		this.audioContext = new AudioContext();
		this.sourceNode = this.audioContext.createMediaStreamSource(this.mediaStream);

		this.inputAnalyser = this.audioContext.createAnalyser();
		this.inputAnalyser.fftSize = 256;
		this.sourceNode.connect(this.inputAnalyser);

		this.processorNode = this.audioContext.createScriptProcessor(4096, 1, 1);
		this.processorNode.onaudioprocess = (event) => {
			if (!this.active || this.ws?.readyState !== WebSocket.OPEN) return;
			const input = event.inputBuffer.getChannelData(0);
			const downsampled = downsampleBuffer(input, this.audioContext.sampleRate, INPUT_SAMPLE_RATE);
			const pcm16 = floatTo16BitPCM(downsampled);
			this.ws.send(pcm16.buffer);
		};
		this.sourceNode.connect(this.processorNode);
		// Necessaire pour que onaudioprocess se declenche sur certains navigateurs,
		// meme si on ne veut pas entendre le micro en direct.
		this.processorNode.connect(this.audioContext.destination);
	}

	/** Niveau du micro (0-1), pour animer la tuile "toi" pendant que tu parles. */
	getInputLevel() {
		return this._levelFromAnalyser(this.inputAnalyser);
	}

	/** Niveau de l'audio de reponse (0-1), pour animer la tuile de la persona. */
	getOutputLevel() {
		return this._levelFromAnalyser(this.outputAnalyser);
	}

	/** @param {AnalyserNode | null} analyser */
	_levelFromAnalyser(analyser) {
		if (!analyser) return 0;
		const data = new Uint8Array(analyser.frequencyBinCount);
		analyser.getByteTimeDomainData(data);
		let sumSquares = 0;
		for (let i = 0; i < data.length; i++) {
			const v = (data[i] - 128) / 128;
			sumSquares += v * v;
		}
		return Math.min(1, Math.sqrt(sumSquares / data.length) * 4);
	}

	_stopMic() {
		this.active = false;
		try {
			this.processorNode?.disconnect();
		} catch {
			/* deja deconnecte */
		}
		try {
			this.sourceNode?.disconnect();
		} catch {
			/* deja deconnecte */
		}
		this.mediaStream?.getTracks().forEach((t) => t.stop());
		this.audioContext?.close().catch(() => {});
		this.audioContext = null;
		this.inputAnalyser = null;
	}

	/** @param {unknown} data @returns {any} null si ce n'est pas du JSON */
	_parseJson(data) {
		if (typeof data !== 'string') return null;
		try {
			return JSON.parse(data);
		} catch {
			return null;
		}
	}

	/** @param {any} payload */
	_onPayload(payload) {
		if (payload.type === 'transcript') this.handlers.onTranscript?.(payload);
		else if (payload.type === 'error') this.handlers.onError?.(payload.message);
		else if (payload.type === 'status') {
			if (payload.state === 'interrupted') this._clearPlayback();
			if (payload.state === 'finished') {
				this.finished = true;
				this.active = false;
			}
			this.handlers.onStatus?.(payload.state);
		}
	}

	/** Coupe l'audio deja recu mais pas encore joue (tu as repris la parole). */
	_clearPlayback() {
		for (const source of this.playingSources) source.stop();
		this.playingSources.clear();
		this.playbackTime = 0;
	}

	_playbackEnd() {
		const remaining = this.playbackContext ? this.playbackTime - this.playbackContext.currentTime : 0;
		return new Promise((resolve) => setTimeout(resolve, Math.max(0, remaining * 1000)));
	}

	/** @param {ArrayBuffer} arrayBuffer */
	_playAudioChunk(arrayBuffer) {
		if (!this.playbackContext) {
			this.playbackContext = new AudioContext({ sampleRate: OUTPUT_SAMPLE_RATE });
			this.playbackTime = this.playbackContext.currentTime;
			this.outputAnalyser = this.playbackContext.createAnalyser();
			this.outputAnalyser.fftSize = 256;
			this.outputAnalyser.connect(this.playbackContext.destination);
		}
		const int16 = new Int16Array(arrayBuffer);
		const float32 = new Float32Array(int16.length);
		for (let i = 0; i < int16.length; i++) float32[i] = int16[i] / 0x8000;

		const buffer = this.playbackContext.createBuffer(1, float32.length, OUTPUT_SAMPLE_RATE);
		buffer.copyToChannel(float32, 0);

		const source = this.playbackContext.createBufferSource();
		source.buffer = buffer;
		source.connect(this.outputAnalyser);

		const now = this.playbackContext.currentTime;
		const startAt = Math.max(now, this.playbackTime);
		source.onended = () => this.playingSources.delete(source);
		this.playingSources.add(source);
		source.start(startAt);
		this.playbackTime = startAt + buffer.duration;
	}

	/**
	 * Raccroche. Se termine quand le serveur a ferme la connexion, donc apres la
	 * sauvegarde des dernieres paroles (2 secondes au plus).
	 */
	async stop() {
		this.stopped = true;
		this._stopMic();
		this._clearPlayback();
		const ws = this.ws;
		if (!ws || ws.readyState === WebSocket.CLOSED) return;
		if (ws.readyState === WebSocket.OPEN) {
			const closed = new Promise((resolve) => ws.addEventListener('close', resolve, { once: true }));
			ws.send(JSON.stringify({ type: 'end' }));
			await Promise.race([closed, new Promise((resolve) => setTimeout(resolve, 2000))]);
		}
		ws.close();
	}
}
