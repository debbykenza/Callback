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

// Apres l'au revoir du recruteur, l'appel reste ouvert le temps que le candidat lui reponde.
const FAREWELL_MIN_MS = 4000;
const FAREWELL_MAX_MS = 10000;
const FAREWELL_SILENCE_MS = 1500;
const VOICE_LEVEL = 0.08;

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

/** Volume actuel, de 0 a 1. @param {AnalyserNode | null} analyser */
function levelOf(analyser) {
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

/** Volume du micro avant l'appel, pour que le candidat voie qu'il marche. */
export class MicMeter {
	/** @param {MediaStream} stream */
	constructor(stream) {
		this.context = new AudioContext();
		this.analyser = this.context.createAnalyser();
		this.analyser.fftSize = 256;
		this.context.createMediaStreamSource(stream).connect(this.analyser);
	}

	level() {
		return levelOf(this.analyser);
	}

	close() {
		this.context.close().catch(() => {});
	}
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
 *   onPartial?: (t: {role: string, text: string, persona: string | null}) => void,
 *   onTranscript?: (t: {role: string, text: string, persona: string | null}) => void,
 *   onStep?: (step: number, yourTurn: boolean) => void,
 *   onError?: (message: string) => void,
 *   onClose?: () => void
 * }} VoiceHandlers
 */
export class VoiceInterview {
	/**
	 * @param {string} wsUrl
	 * @param {string | null} token Token de connexion, envoye en premier message (un
	 *   WebSocket natif ne peut pas envoyer de header Authorization).
	 * @param {MediaStream} micStream Micro deja autorise. C'est la page qui l'a ouvert, et
	 *   elle qui le ferme. La camera ne passe jamais par ici : seul le son est envoye.
	 * @param {VoiceHandlers} handlers
	 */
	constructor(wsUrl, token, micStream, handlers = {}) {
		this.wsUrl = wsUrl;
		this.token = token;
		this.handlers = handlers;
		this.mediaStream = micStream;
		/** @type {WebSocket | null} */
		this.ws = null;
		/** @type {AudioContext | null} */
		this.audioContext = null;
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
		/** Recruteur dont l'audio arrive ; celui qu'on entend est donne par getSpeaker(). @type {string | null} */
		this.incomingSpeaker = null;
		/** Ce qui est joue ou va l'etre. @type {{end: number, speaker: string | null}[]} */
		this.schedule = [];
		/** Derniere prise de parole d'un recruteur, pour « Répéter ». @type {{data: ArrayBuffer, speaker: string | null}[]} */
		this.lastTurn = [];
		this.turnEnded = false;
		this.active = false;
		/** true apres stop() : l'utilisateur a raccroche. */
		this.stopped = false;
		/** true quand le recruteur a conclu l'entretien. */
		this.finished = false;
	}

	/** Se termine quand l'entretien vocal est pret ; echoue si la connexion est refusee. */
	async start() {
		try {
			this._startMic();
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
				else if (typeof event.data !== 'string') this._onAudio(event.data);
			};
			ws.onclose = async () => {
				if (!ready) {
					this._stopMic();
					reject(new Error('Impossible de se connecter au serveur vocal.'));
					return;
				}
				// Laisse le recruteur finir son au revoir, puis le candidat dire le sien.
				if (this.finished && !this.stopped) await this._playbackEnd();
				if (this.finished && !this.stopped) await this._farewell();
				this._stopMic();
				this.playbackContext?.close().catch(() => {});
				this.playbackContext = null;
				this.outputAnalyser = null;
				this.handlers.onClose?.();
			};
		});
	}

	_startMic() {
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
		return levelOf(this.inputAnalyser);
	}

	/** Niveau de l'audio de reponse (0-1), pour animer la tuile de la persona. */
	getOutputLevel() {
		return levelOf(this.outputAnalyser);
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
		if (payload.type === 'partial') this.handlers.onPartial?.(payload);
		else if (payload.type === 'transcript') {
			if (payload.role === 'assistant') this.turnEnded = true;
			this.handlers.onTranscript?.(payload);
		} else if (payload.type === 'speaker') this.incomingSpeaker = payload.persona;
		else if (payload.type === 'step') this.handlers.onStep?.(payload.step, payload.your_turn);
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
		this.schedule = [];
		this.playbackTime = 0;
	}

	/** @param {ArrayBuffer} data */
	_onAudio(data) {
		if (this.turnEnded) {
			this.lastTurn = [];
			this.turnEnded = false;
		}
		this.lastTurn.push({ data, speaker: this.incomingSpeaker });
		this._playAudioChunk(data, this.incomingSpeaker);
	}

	/** Rejoue la derniere prise de parole, sans rien demander au serveur. */
	repeat() {
		if (!this.lastTurn.length) return;
		this._clearPlayback();
		for (const { data, speaker } of this.lastTurn) this._playAudioChunk(data, speaker);
	}

	/** Recruteur que l'on entend en ce moment, ou null. L'audio arrive plus vite qu'il n'est joue. */
	getSpeaker() {
		const now = this.playbackContext?.currentTime ?? 0;
		this.schedule = this.schedule.filter((s) => s.end > now);
		return this.schedule.length ? this.schedule[0].speaker : null;
	}

	_playbackEnd() {
		const remaining = this.playbackContext ? this.playbackTime - this.playbackContext.currentTime : 0;
		return new Promise((resolve) => setTimeout(resolve, Math.max(0, remaining * 1000)));
	}

	/** Attend que le candidat ait fini de dire au revoir. Rien n'est plus envoye au serveur. */
	async _farewell() {
		this.handlers.onStatus?.('farewell');
		const start = performance.now();
		let quietSince = start;
		while (!this.stopped) {
			await new Promise((resolve) => setTimeout(resolve, 100));
			const now = performance.now();
			if (this.getInputLevel() > VOICE_LEVEL || this.getSpeaker()) quietSince = now;
			const elapsed = now - start;
			if (elapsed > FAREWELL_MAX_MS || (elapsed > FAREWELL_MIN_MS && now - quietSince > FAREWELL_SILENCE_MS)) return;
		}
	}

	/** @param {ArrayBuffer} arrayBuffer @param {string | null} speaker */
	_playAudioChunk(arrayBuffer, speaker) {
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
		this.schedule.push({ end: this.playbackTime, speaker });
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
