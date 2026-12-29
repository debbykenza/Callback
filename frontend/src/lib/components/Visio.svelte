<script>
	import { createEventDispatcher, onDestroy, tick } from 'svelte';
	import { API_BASE } from '$lib/api.js';
	import { auth, getToken } from '$lib/auth.js';
	import { eachOne, personaLook, personaNames } from '$lib/personas.js';
	import { settingOption } from '$lib/settings.js';
	import { MicMeter, VoiceInterview, wsUrlFor } from '$lib/voice.js';
	import CallIcon from './CallIcon.svelte';
	import PersonaAvatar from './PersonaAvatar.svelte';
	import RecruiterTile from './RecruiterTile.svelte';
	import SelfView from './SelfView.svelte';
	import SoundBars from './SoundBars.svelte';

	/** @type {any} */
	export let session;
	/** Tous les recruteurs. @type {import('$lib/personas.js').Persona[]} */
	export let personas;
	/** La fiche est en cours de redaction. */
	export let ending = false;

	/** `write` : continuer a l'ecrit ; `finish` : terminer et voir le bilan ; `left` : relire l'entretien. */
	const dispatch = createEventDispatcher();

	/** Salle d'attente, connexion, appel, raccroche avant la fin, entretien termine. @type {'lobby' | 'joining' | 'call' | 'left' | 'done'} */
	let stage = 'lobby';
	/** @type {string | null} */
	let error = null;

	// --- Micro et camera ---
	/** @type {MediaStream | null} */
	let mic = null;
	let micOn = false;
	/** Reste dans cette page : elle n'est jamais donnee a l'appel. @type {MediaStream | null} */
	let camera = null;
	/** Autorisation en cours, pour ignorer un double clic. */
	let asking = false;
	/** Mesure le son dans la salle d'attente, pour voir que le micro marche. @type {MicMeter | null} */
	let meter = null;

	// --- Appel ---
	/** @type {VoiceInterview | null} */
	let call = null;
	let step = session.step;
	/** Les questions du recruteur sont finies : le candidat pose les siennes. */
	let yourTurn = session.your_turn;
	/** Le recruteur a dit au revoir : l'appel se ferme dans quelques secondes. */
	let farewell = false;
	let seconds = 0;
	let showText = true;
	/** Recruteur que l'on entend. @type {string | null} */
	let speaking = null;
	let voiceLevel = 0;
	let micLevel = 0;
	/** Derniere prise de parole d'un recruteur. @type {{persona: string, text: string}} */
	let question = lastQuestion();
	/** Dernier texte de chaque recruteur : l'un peut encore parler quand le texte de l'autre arrive. @type {Record<string, string>} */
	let said = {};
	/** Ce que le candidat dit depuis la derniere question. */
	let answer = '';
	let frame = 0;
	/** @type {ReturnType<typeof setInterval> | undefined} */
	let clock;
	/** @type {HTMLElement} */
	let panelEl;

	function lastQuestion() {
		const last = session.messages.filter((/** @type {any} */ m) => m.role === 'assistant').at(-1);
		return { persona: last?.persona ?? session.personas[0], text: last?.content ?? '' };
	}

	$: jury = session.personas.length > 1;
	$: size = session.personas.length;
	$: names = personaNames(session.personas, personas);
	$: people = /** @type {import('$lib/personas.js').Persona[]} */ (
		session.personas.map((/** @type {string} */ id) => personas.find((p) => p.id === id))
	);
	$: initial = ($auth.user?.name?.trim()?.[0] || $auth.user?.email?.[0] || '?').toUpperCase();
	// Les membres du jury parlent a tour de role : on sait qui reagira a cette reponse.
	$: next = session.personas[(session.personas.indexOf(question.persona) + 1) % session.personas.length];
	$: eager = jury && stage === 'call' && !speaking && answer.split(' ').length > 6 ? next : null;
	$: time = `${String(Math.floor(seconds / 60)).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`;
	$: hint = !micOn
		? 'Allume ton micro pour pouvoir répondre. La caméra est facultative.'
		: camera
			? 'Ton micro et ta caméra sont allumés.'
			: 'Ton micro est allumé. Tu peux aussi allumer ta caméra.';

	/** @param {string} id @param {typeof stage} current @param {string | null} voice @param {string | null} keen @param {boolean} open */
	function statusOf(id, current, voice, keen, open) {
		if (current === 'done') return 'A rendu son avis';
		if (current === 'left') return "T'attend";
		if (voice === id) return 'Te parle';
		if (voice) return 'Prend des notes';
		if (!open) return "T'attend";
		return keen === id ? 'Veut rebondir' : "T'écoute";
	}

	$: caption = farewell
		? { who: "Dis au revoir, l'appel va se fermer tout seul", text: question.text, color: '#7fe3d4', faded: true }
		: !micOn
		? { who: 'Ton micro est coupé', text: 'Réactive-le pour répondre.', color: '#ffc58f', faded: true }
		: speaking || !answer
			? {
					who: speaking ? `${personaNames([speaking], personas)} te parle` : jury ? "À toi, le jury t'écoute" : `À toi, ${names} t'écoute`,
					text: (speaking && said[speaking]) || question.text,
					color: personaLook(speaking ?? question.persona).bright,
					faded: !speaking
				}
			: { who: jury ? "Toi, le jury t'écoute" : `Toi, ${names} t'écoute`, text: answer, color: '#7fe3d4', faded: false };

	/** @param {MediaStreamConstraints} constraints @param {string} device */
	async function open(constraints, device) {
		asking = true;
		error = null;
		try {
			if (!navigator.mediaDevices) {
				throw new Error(`Ce navigateur ne donne pas accès à ${device} sur cette page. Ouvre le site en https ou sur localhost.`);
			}
			return await navigator.mediaDevices.getUserMedia(constraints);
		} catch (e) {
			const reason = /** @type {any} */ (e);
			error =
				{
					NotAllowedError: `Ton navigateur bloque ${device}. Autorise l'accès près de la barre d'adresse, puis réessaie.`,
					NotFoundError: `Aucun appareil trouvé pour ${device}. Vérifie qu'il est branché, puis réessaie.`,
					NotReadableError: `Une autre application utilise déjà ${device}. Ferme-la, puis réessaie.`
				}[/** @type {string} */ (reason.name)] ?? reason.message;
			return null;
		} finally {
			asking = false;
		}
	}

	/** @param {MediaStream | null} stream */
	const close = (stream) => stream?.getTracks().forEach((track) => track.stop());

	async function toggleMic() {
		if (asking) return;
		if (mic) {
			// Micro coupe : la piste reste ouverte mais n'envoie que du silence.
			micOn = !micOn;
			for (const track of mic.getAudioTracks()) track.enabled = micOn;
			return;
		}
		mic = await open({ audio: true }, 'ton micro');
		if (!mic) return;
		micOn = true;
		meter = new MicMeter(mic);
		watch();
	}

	async function toggleCamera() {
		if (asking) return;
		if (camera) {
			close(camera); // la lampe de la camera s'eteint aussi
			camera = null;
		} else {
			camera = await open({ video: { width: { ideal: 1280 }, height: { ideal: 720 } } }, 'ta caméra');
		}
	}

	/** Suit le son a chaque image, avec un leger lissage. */
	function watch() {
		cancelAnimationFrame(frame);
		const update = () => {
			micLevel = micLevel * 0.55 + (micOn ? (call?.getInputLevel() ?? meter?.level() ?? 0) : 0) * 0.45;
			voiceLevel = voiceLevel * 0.55 + (call?.getOutputLevel() ?? 0) * 0.45;
			const heard = call?.getSpeaker() ?? null;
			if (heard && !speaking) answer = '';
			speaking = heard;
			frame = requestAnimationFrame(update);
		};
		update();
	}

	async function join() {
		if (!mic || !micOn || stage === 'joining') return;
		stage = 'joining';
		error = null;
		question = lastQuestion();
		answer = '';
		const current = new VoiceInterview(wsUrlFor(API_BASE, session.id), getToken(), mic, {
			onPartial: ({ role, persona, text }) => {
				if (role === 'user') answer = text;
				else if (persona) {
					question = { persona, text };
					said[persona] = text;
				}
			},
			onStep: (number, turn) => {
				step = number;
				yourTurn = turn;
			},
			onStatus: (state) => {
				if (state === 'farewell') farewell = true;
			},
			onError: (message) => (error = message),
			onClose: () => {
				if (call !== current) return; // deja raccroche
				leave(current.finished ? 'done' : 'left');
			}
		});
		call = current;
		try {
			await current.start();
			if (call !== current) return;
			meter?.close();
			meter = null;
			stage = 'call';
			clock ??= setInterval(() => (seconds += 1), 1000);
		} catch (e) {
			if (call !== current) return;
			call = null;
			stage = 'lobby';
			error = /** @type {Error} */ (e).message ?? 'Impossible de rejoindre la visio.';
		}
	}

	/** Ferme l'appel, le micro et la camera. @param {'done' | 'left'} next */
	async function leave(next) {
		const current = call;
		call = null;
		release();
		await current?.stop();
		stage = next;
		dispatch('left');
		await tick();
		panelEl?.focus();
	}

	function release() {
		cancelAnimationFrame(frame);
		clearInterval(clock);
		clock = undefined;
		meter?.close();
		meter = null;
		close(mic);
		close(camera);
		mic = camera = null;
		micOn = false;
		speaking = null;
		voiceLevel = micLevel = 0;
	}

	async function writeInstead() {
		const current = call;
		call = null;
		release();
		await current?.stop(); // les dernieres paroles sont enregistrees avant de fermer
		dispatch('write');
	}

	onDestroy(() => {
		const current = call;
		call = null;
		if (typeof window !== 'undefined') release(); // onDestroy s'execute aussi cote serveur
		current?.stop();
	});

	/** Place des recruteurs selon leur nombre. Le mode ordinateur les range dans la colonne de droite. @type {Record<number, string>} */
	const JURY_GRID = {
		2: 'h-40 grid-cols-2 sm:h-full sm:grid-cols-1 sm:grid-rows-2',
		3: 'h-36 grid-cols-3 sm:h-full sm:grid-cols-1 sm:grid-rows-3',
		4: 'h-64 grid-cols-2 grid-rows-2 sm:h-full'
	};

	const CONTROL =
		'flex min-h-[60px] max-w-32 flex-1 basis-[84px] flex-col items-center justify-center gap-1 rounded-[14px] px-1 py-1.5 text-[13px] font-semibold leading-tight text-white focus-visible:outline focus-visible:outline-[3px] focus-visible:outline-offset-2 focus-visible:outline-teal-100 disabled:opacity-40';
	const TOGGLE =
		'flex min-h-12 flex-1 basis-44 items-center justify-center gap-2 rounded-xl border px-3.5 text-[14.5px] font-semibold focus-visible:outline focus-visible:outline-[3px] focus-visible:outline-offset-2 focus-visible:outline-teal-600';
	const ON = 'border-[#a9c5c0] bg-white text-teal-900';
	const OFF = 'border-teal-900 bg-teal-900 text-white';
</script>

{#if stage === 'lobby' || stage === 'joining'}
	<div class="mx-auto flex max-w-[980px] flex-col gap-6 px-5 py-8">
		<div>
			<h1 class="font-display text-[30px] font-bold leading-tight text-teal-900">
				{names} {jury ? "t'attendent" : "t'attend"} en visio
			</h1>
			<p class="mt-2 text-[15px] text-[#55716d]">
				{session.job_title}. {settingOption('duration', session.settings.duration)?.hint}
			</p>
		</div>
		{#if error}
			<div role="alert" class="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>
		{/if}
		<div class="grid gap-6 md:grid-cols-[3fr_2fr]">
			<div class="flex min-w-0 flex-col gap-3">
				<div class="relative h-64 overflow-hidden rounded-[20px] bg-[#17332f] sm:h-[340px]">
					<SelfView stream={camera} {initial} />
					{#if micOn}
						<div class="absolute bottom-3.5 left-3.5 rounded-[10px] bg-teal-700 px-3 py-2">
							<SoundBars level={micLevel} count={9} />
						</div>
					{/if}
				</div>
				<div class="flex flex-wrap gap-2.5">
					<button type="button" aria-pressed={micOn} on:click={toggleMic} class="{TOGGLE} {micOn ? ON : OFF}">
						<CallIcon name="mic" off={!micOn} />
						{micOn ? 'Micro allumé' : 'Allumer mon micro'}
					</button>
					<button type="button" aria-pressed={!!camera} on:click={toggleCamera} class="{TOGGLE} {camera ? ON : OFF}">
						<CallIcon name="camera" off={!camera} />
						{camera ? 'Caméra allumée' : 'Allumer ma caméra'}
					</button>
				</div>
			</div>
			<div class="flex flex-col justify-between gap-5">
				<ul class="flex flex-col gap-4 rounded-[20px] bg-teal-100 px-5 py-5">
					{#each people as persona, i (persona.id)}
						<li class="flex items-center gap-3.5">
							<PersonaAvatar ids={[persona.id]} size={72} />
							<div>
								<div class="font-display text-lg font-bold leading-snug text-teal-900">{persona.name}</div>
								<div class="text-sm text-[#45605c]">{persona.title}</div>
								<div class="text-sm font-semibold text-teal-700">
									{!jury
										? "Mène tout l'entretien"
										: i === 0
											? "Ouvre l'entretien"
											: session.settings.difficulty === 'easy'
												? 'Prend le relais'
												: 'Rebondit et relance'}
								</div>
							</div>
						</li>
					{/each}
				</ul>
				<div>
					<h2 class="font-display text-lg font-bold text-teal-900">Ta caméra reste privée</h2>
					<p class="mt-1 text-[15px] text-[#45605c]">
						Ton image s'affiche seulement sur ton écran. Elle n'est ni envoyée ni enregistrée, et ne compte pas dans ta note.
					</p>
				</div>
				<div>
					<p role="status" class="mb-3 text-[15px] font-semibold text-teal-900">{hint}</p>
					<div class="flex flex-wrap gap-2.5">
						<button
							type="button"
							on:click={join}
							disabled={!micOn || stage === 'joining'}
							class="min-h-12 rounded-xl bg-teal-900 px-6 text-[15px] font-semibold text-white disabled:cursor-not-allowed disabled:bg-[#dfe9e7] disabled:text-[#55716d]"
						>
							{stage === 'joining' ? 'Connexion...' : 'Rejoindre la visio'}
						</button>
						<button
							type="button"
							on:click={writeInstead}
							class="min-h-12 rounded-xl border border-[#a9c5c0] bg-white px-6 text-[15px] font-semibold text-teal-900"
						>
							Je préfère l'écrit
						</button>
					</div>
				</div>
			</div>
		</div>
	</div>
{:else}
	<div class="mx-auto max-w-[1080px] px-3 py-4 sm:px-4">
		<div class="flex flex-col gap-3 rounded-3xl bg-[#0b1f1c] p-3 sm:p-3.5">
			<div class="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 px-1.5 pt-0.5 text-white">
				<h1 class="font-display text-lg font-bold">Visio avec {names}</h1>
				<div class="flex gap-4 text-[14.5px] font-semibold">
					<span>{farewell ? "Fin de l'entretien" : yourTurn ? 'À toi de poser tes questions' : `Question ${step} sur ${session.steps}`}</span>
					<span class="tabular-nums" aria-label="Durée de l'appel">{time}</span>
				</div>
			</div>
			{#if error}
				<div role="alert" class="rounded-xl bg-[#fee2e2] px-4 py-3 text-sm text-[#8a1f1f]">{error}</div>
			{/if}

			<!-- En jury, le candidat a la plus grande image : a gauche sur ordinateur, sous les recruteurs sur telephone. -->
			<div class="grid gap-3 {jury ? 'sm:h-[440px] sm:grid-cols-[2fr_1fr]' : 'sm:h-[350px] sm:grid-cols-2'}">
				<div class="grid min-h-0 gap-2 sm:gap-3 {jury ? `sm:order-2 ${JURY_GRID[size]}` : 'h-60 sm:h-full'}">
					{#each people as persona (persona.id)}
						<RecruiterTile
							{persona}
							count={size}
							talking={speaking === persona.id}
							eager={eager === persona.id}
							level={voiceLevel}
							status={statusOf(persona.id, stage, speaking, eager, micOn)}
						/>
					{/each}
				</div>
				{#if stage === 'call'}
					<div
						class="relative overflow-hidden rounded-2xl border-4 bg-[#17332f] transition-colors {jury ? 'h-[330px]' : 'h-48'} sm:h-full"
						style="border-color:{micOn && !speaking && micLevel > 0.08 ? '#2dd4bf' : 'transparent'}"
					>
						<SelfView stream={camera} {initial} />
						<div
							class="absolute bottom-2 left-2 flex items-center gap-2 rounded-[10px] bg-[#0b1f1c] px-3 py-1 text-[15px] font-semibold text-white"
						>
							{#if !micOn}<CallIcon name="mic" off size={16} />{/if}Toi
						</div>
						{#if micOn && !speaking && micLevel > 0.08}
							<div class="absolute right-2.5 top-2.5 rounded-[10px] bg-teal-700 px-2.5 py-2"><SoundBars level={micLevel} /></div>
						{/if}
					</div>
				{:else}
					<div
						bind:this={panelEl}
						tabindex="-1"
						class="flex flex-col items-start justify-center gap-3 rounded-2xl bg-teal-100 px-6 py-8 text-teal-900 focus:outline-none sm:px-10"
					>
						<h2 class="font-display text-2xl font-bold leading-tight sm:text-[32px]">
							{stage === 'done' ? "L'entretien est terminé" : 'Tu as raccroché'}
						</h2>
						<p class="max-w-md text-base leading-relaxed sm:text-lg" role="status">
							{#if ending}
								{jury ? `${names} se concertent...` : `${names} rédige ton bilan...`}
							{:else if stage === 'done'}
								{jury ? `${names} ont ${eachOne(session.personas)} leur avis.` : `${names} a son avis.`} Ton micro et ta caméra sont
								éteints.
							{:else}
								{yourTurn ? "C'était à toi de poser tes questions." : `Tu en étais à la question ${step} sur ${session.steps}.`} Tes réponses sont gardées, ton micro et ta caméra sont éteints.
							{/if}
						</p>
						<div class="mt-2 flex flex-wrap gap-2.5">
							<button
								type="button"
								disabled={ending}
								on:click={() => dispatch('finish')}
								class="min-h-12 rounded-xl bg-teal-900 px-6 text-[15px] font-semibold text-white disabled:opacity-50"
							>
								{jury ? 'Voir le bilan du jury' : 'Voir le bilan'}
							</button>
							{#if stage === 'left' && !ending}
								<button
									type="button"
									on:click={() => (stage = 'lobby')}
									class="min-h-12 rounded-xl border border-[#7fb5ad] bg-white px-5 text-[15px] font-semibold"
								>
									Reprendre la visio
								</button>
							{/if}
						</div>
					</div>
				{/if}
			</div>

			{#if stage === 'call'}
				<div class="max-h-40 min-h-[88px] overflow-y-auto rounded-2xl bg-[#17332f] px-5 py-3.5">
					<div class="text-[14.5px] font-semibold" style="color:{caption.color}">{caption.who}</div>
					<p class="mt-1 text-[18px] leading-snug" style="color:{caption.faded || !showText ? '#cfe3df' : '#fff'}">
						{showText || (!micOn && !farewell) ? caption.text : 'Le texte est caché.'}
					</p>
				</div>
				<div class="flex flex-wrap justify-center gap-2.5">
					<button
						type="button"
						aria-pressed={micOn}
						on:click={toggleMic}
						class={CONTROL}
						style="background:{micOn ? '#1f423d' : '#9a4a12'}"
					>
						<CallIcon name="mic" off={!micOn} size={22} />{micOn ? 'Micro' : 'Micro coupé'}
					</button>
					<button
						type="button"
						aria-pressed={!!camera}
						on:click={toggleCamera}
						class={CONTROL}
						style="background:{camera ? '#1f423d' : '#9a4a12'}"
					>
						<CallIcon name="camera" off={!camera} size={22} />{camera ? 'Caméra' : 'Caméra éteinte'}
					</button>
					<button type="button" on:click={() => call?.repeat()} class="{CONTROL} bg-[#1f423d]">
						<CallIcon name="repeat" size={22} />Répéter
					</button>
					<button type="button" on:click={() => (showText = !showText)} class="{CONTROL} bg-[#1f423d]">
						<CallIcon name="text" size={22} />{showText ? 'Cacher le texte' : 'Afficher le texte'}
					</button>
					<button type="button" on:click={() => leave(call?.finished ? 'done' : 'left')} class="{CONTROL} bg-[#c2321f]">
						<CallIcon name="hangup" size={22} />Raccrocher
					</button>
				</div>
			{/if}
		</div>
		{#if stage !== 'done' && !ending && !farewell}
			<div class="pt-2 text-center">
				<button type="button" on:click={writeInstead} class="min-h-11 px-3 text-sm font-semibold text-teal-700">
					Continuer à l'écrit
				</button>
			</div>
		{/if}
	</div>
{/if}
