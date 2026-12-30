<script>
	import { onMount, onDestroy, tick } from 'svelte';
	import { page } from '$app/stores';
	import { goto } from '$app/navigation';
	import { browser } from '$app/environment';
	import { getSession, sendAnswer, endSession, listPersonas } from '$lib/api.js';
	import { auth } from '$lib/auth.js';
	import { eachOne, personaLook, personaNames } from '$lib/personas.js';
	import { settingsLabel } from '$lib/settings.js';
	import PersonaAvatar from '$lib/components/PersonaAvatar.svelte';
	import Visio from '$lib/components/Visio.svelte';

	$: id = $page.params.id;

	/** @type {any} */
	let session = null;
	/** @type {import('$lib/personas.js').Persona[]} */
	let personas = [];
	/** Ecran affiche : l'echange ecrit, ou la visio (salle d'attente comprise). @type {'ecrit' | 'visio'} */
	let view = 'ecrit';
	let draft = '';
	let sending = false;
	let ending = false;
	/** @type {string | null} */
	let error = null;
	/** @type {HTMLDivElement} */
	let scrollEl;

	// --- Plein ecran ---
	/** @type {HTMLDivElement} */
	let containerEl;
	let isFullscreen = false;

	function onFullscreenChange() {
		const doc = /** @type {any} */ (document);
		const fsEl = document.fullscreenElement || doc.webkitFullscreenElement;
		isFullscreen = fsEl === containerEl;
	}

	async function toggleFullscreen() {
		try {
			if (!isFullscreen) {
				const el = /** @type {any} */ (containerEl);
				if (el.requestFullscreen) await el.requestFullscreen();
				else if (el.webkitRequestFullscreen) el.webkitRequestFullscreen();
			} else {
				const doc = /** @type {any} */ (document);
				if (document.exitFullscreen) await document.exitFullscreen();
				else if (doc.webkitExitFullscreen) doc.webkitExitFullscreen();
			}
		} catch {
			error = "Le plein écran n'est pas disponible sur ce navigateur.";
		}
	}

	$: isOver = session && session.status !== 'active';
	$: jury = session?.personas.length > 1;
	$: crowded = session?.personas.length > 2;
	$: names = session ? personaNames(session.personas, personas) : '';
	$: userInitial = ($auth.user?.name?.trim()?.[0] || $auth.user?.email?.[0] || '?').toUpperCase();
	$: lastSpeaker = session?.messages.filter((/** @type {any} */ m) => m.role === 'assistant').at(-1)?.persona;

	/** @param {string} persona */
	$: statusOf = (persona) => {
		if (isOver) return 'A rendu son avis';
		if (sending) return 'Réfléchit à la suite';
		if (session.your_turn && persona === lastSpeaker) return 'Attend tes questions';
		return persona === lastSpeaker ? 'Attend ta réponse' : 'Écoute et prend des notes';
	};

	/**
	 * Precise pourquoi un recruteur prend la parole : « , rebondit sur ta réponse ».
	 * @param {any[]} messages @param {number} index
	 */
	function reason(messages, index) {
		const message = messages[index];
		if (message.role !== 'assistant') return '';
		if (messages[index - 1]?.only_asks && !(isOver && index === messages.length - 1)) return ', répond à ta question';
		if (message.is_followup) return jury ? ', rebondit sur ta réponse' : ', relance sur ta réponse';
		const previous = messages.slice(0, index).findLast((m) => m.role === 'assistant')?.persona;
		const last = isOver && index === messages.length - 1;
		if (!previous || previous === message.persona || last) return '';
		return `, prend le relais de ${personaNames([previous], personas)}`;
	}

	async function scrollToBottom() {
		await tick();
		if (scrollEl) scrollEl.scrollTop = scrollEl.scrollHeight;
	}

	onMount(async () => {
		document.addEventListener('fullscreenchange', onFullscreenChange);
		document.addEventListener('webkitfullscreenchange', onFullscreenChange);
		try {
			[session, personas] = await Promise.all([getSession(id), listPersonas()]);
			if (session.status === 'active' && $page.url.searchParams.get('mode') === 'visio') view = 'visio';
			await scrollToBottom();
		} catch (e) {
			error = e.message;
		}
	});

	async function noQuestion() {
		draft = session.settings.language === 'en' ? "No, that's all clear, thank you." : "Non, c'est très clair, merci.";
		await send();
	}

	async function send() {
		if (!draft.trim() || sending || isOver) return;
		sending = true;
		error = null;
		const content = draft;
		const before = session;
		draft = '';
		// La reponse s'affiche tout de suite, sans attendre la question suivante.
		session = { ...session, messages: [...session.messages, { role: 'user', content }] };
		scrollToBottom();
		try {
			session = await sendAnswer(id, content);
			await scrollToBottom();
		} catch (e) {
			error = e.message;
			session = before;
			draft = content;
		} finally {
			sending = false;
		}
	}

	async function finish() {
		ending = true;
		error = null;
		scrollToBottom();
		try {
			if (isFullscreen) await toggleFullscreen();
			await endSession(id);
			goto(`/summary/${id}`);
		} catch (e) {
			view = 'ecrit';
			error = e.message;
			ending = false;
		}
	}

	/** @param {KeyboardEvent} e */
	function onKeydown(e) {
		if (e.key === 'Enter' && !e.shiftKey) {
			e.preventDefault();
			send();
		}
	}

	async function openVisio() {
		if (isFullscreen) await toggleFullscreen();
		error = null;
		view = 'visio';
	}

	async function openWriting() {
		view = 'ecrit';
		await refresh();
		await scrollToBottom();
	}

	/** Recharge ce qui a ete dit pendant l'appel. */
	async function refresh() {
		try {
			session = await getSession(id);
		} catch (e) {
			error = e.message;
		}
	}

	onDestroy(() => {
		// onDestroy s'execute aussi cote serveur (SSR) contrairement a onMount —
		// `document` n'existe pas dans cet environnement, d'ou la garde `browser`.
		if (browser) {
			document.removeEventListener('fullscreenchange', onFullscreenChange);
			document.removeEventListener('webkitfullscreenchange', onFullscreenChange);
			if (document.fullscreenElement === containerEl) document.exitFullscreen?.().catch(() => {});
		}
	});
</script>

{#if session && view === 'visio'}
	<Visio {session} {personas} {ending} on:write={openWriting} on:finish={finish} on:left={refresh} />
{:else}
	<div
		bind:this={containerEl}
		class="mx-auto flex min-h-[600px] max-w-[860px] flex-col gap-3.5 bg-[#f5f9f8] px-4 py-5 sm:px-5"
		class:h-screen={isFullscreen}
		class:h-[calc(100dvh-73px)]={!isFullscreen}
	>
		{#if error}
			<div role="alert" class="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>
		{/if}

		{#if session}
			<div class="flex flex-wrap items-center justify-between gap-2.5">
				<div class="min-w-0">
					<h1 class="font-display text-xl font-bold text-teal-900">
						{jury ? 'Entretien devant un jury' : `Entretien avec ${names}`}
					</h1>
					<div class="text-[13.5px] text-[#55716d]">
						{session.job_title}{settingsLabel(session.settings) ? ` · ${settingsLabel(session.settings)}` : ''}
					</div>
				</div>
				<div class="flex flex-wrap items-center gap-2">
					<button
						type="button"
						on:click={toggleFullscreen}
						class="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg bg-[#e6f4f2] text-teal-900"
						aria-label={isFullscreen ? "Quitter le plein écran" : "Passer en plein écran"}
						title={isFullscreen ? "Quitter le plein écran" : "Passer en plein écran"}
					>
						{#if isFullscreen}
							<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
								<path d="M9 3v3a2 2 0 0 1-2 2H4M21 8h-3a2 2 0 0 1-2-2V3M3 16h3a2 2 0 0 1 2 2v3M16 21v-3a2 2 0 0 1 2-2h3" />
							</svg>
						{:else}
							<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
								<path d="M8 3H5a2 2 0 0 0-2 2v3M16 3h3a2 2 0 0 1 2 2v3M8 21H5a2 2 0 0 1-2-2v-3M16 21h3a2 2 0 0 0 2-2v-3" />
							</svg>
						{/if}
					</button>
					{#if !isOver}
						<button
							type="button"
							on:click={openVisio}
							disabled={sending || ending}
							class="min-h-11 rounded-lg bg-[#d9efec] px-4 text-sm font-semibold text-teal-900 disabled:opacity-50"
						>
							Passer en visio
						</button>
						<button
							type="button"
							on:click={finish}
							disabled={sending || ending}
							class="min-h-11 rounded-lg bg-[#fee2c7] px-4 text-sm font-semibold text-[#8a4415] disabled:opacity-50"
						>
							Terminer l'entretien
						</button>
					{/if}
				</div>
			</div>

			<div class="grid gap-2 sm:gap-3" style="grid-template-columns:repeat({session.personas.length}, minmax(0, 1fr))">
				{#each session.personas as persona (persona)}
					{@const meta = personas.find((p) => p.id === persona)}
					{@const look = personaLook(persona)}
					{@const active = persona === lastSpeaker && !isOver}
					<div
						class="flex items-center rounded-2xl border-2 {crowded ? 'gap-1.5 px-1.5 py-2 sm:gap-3 sm:px-3' : 'gap-3.5 px-3.5 py-3 sm:px-4'} {jury
							? 'flex-col text-center sm:flex-row sm:text-left'
							: ''}"
						style="background:{active ? look.bubble : '#fff'}; border-color:{active ? look.color : '#dde9e7'}"
					>
						<PersonaAvatar ids={[persona]} size={crowded ? 48 : jury ? 68 : 60} />
						<div class="min-w-0">
							<div class="font-display font-bold leading-snug text-teal-900 {crowded ? 'text-base' : 'text-lg'}">{meta?.name ?? persona}</div>
							<div class="text-[13.5px] leading-snug text-[#45605c] {jury ? 'hidden sm:block' : ''}">{meta?.title ?? ''}</div>
							<div class="mt-0.5 text-[13.5px] font-semibold leading-snug {crowded ? 'hidden sm:block' : ''}" style="color:{look.ink}">{statusOf(persona)}</div>
						</div>
					</div>
				{/each}
			</div>

			<!-- svelte-ignore a11y-no-noninteractive-tabindex -->
			<div
				bind:this={scrollEl}
				tabindex="0"
				role="log"
				aria-label={jury ? 'Échange avec le jury' : `Échange avec ${names}`}
				class="min-h-0 flex-1 space-y-4 overflow-y-auto rounded-2xl border border-[#dde9e7] bg-white p-4 sm:p-5"
			>
				{#each session.messages as message, i}
					{@const look = personaLook(message.persona)}
					<div class="flex gap-2.5" class:flex-row-reverse={message.role === 'user'}>
						{#if message.role === 'assistant'}
							<PersonaAvatar ids={[message.persona]} size={36} />
						{:else}
							<div
								aria-hidden="true"
								class="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-teal-100 text-[13px] font-bold text-teal-900"
							>
								{userInitial}
							</div>
						{/if}
						<div
							class="max-w-[80%] rounded-2xl px-4 pb-3 pt-2.5 text-[15px] leading-relaxed"
							style={message.role === 'assistant'
								? `background:${look.bubble}; color:#12201e`
								: 'background:#0b3d3a; color:#fff'}
						>
							<div class="text-[13px] font-semibold" style="color:{message.role === 'assistant' ? look.ink : '#ccfbf1'}">
								{message.role === 'assistant' ? personaNames([message.persona], personas) : 'Toi'}<span class="font-normal"
									>{reason(session.messages, i)}</span
								>
							</div>
							<div class="whitespace-pre-line">{message.content}</div>
						</div>
					</div>
				{/each}
				{#if sending}
					<div role="status" class="text-sm text-[#55716d]">{jury ? `${names} se concertent…` : `${names} réfléchit…`}</div>
				{/if}
			</div>

			{#if isOver || ending}
				<div
					class="flex flex-wrap items-center justify-between gap-3.5 rounded-2xl bg-teal-100 px-5 py-4 text-[15px] text-teal-900"
				>
					<span class="font-semibold" role="status">
						{#if ending}
							{jury ? `${names} se concertent sur ton bilan…` : `${names} rédige ton bilan…`}
						{:else}
							L'entretien est terminé. {jury ? `${names} ont ${eachOne(session.personas)} leur avis.` : `${names} a son avis.`}
						{/if}
					</span>
					<button
						type="button"
						on:click={finish}
						disabled={ending}
						class="min-h-12 rounded-xl bg-teal-900 px-6 font-semibold text-white disabled:opacity-50"
					>
						{jury ? 'Voir le bilan du jury' : 'Voir le bilan'}
					</button>
				</div>
			{:else}
				<div>
					<label for="answer" class="mb-1.5 block text-[13.5px] font-semibold text-teal-900">
						{#if session.your_turn}{jury ? 'Tes questions au jury' : `Tes questions à ${names}`}{:else}{jury
								? 'Ta réponse au jury'
								: `Ta réponse à ${names}`}{/if}{session.settings.language === 'en' ? ', en anglais' : ''}
					</label>
					<div class="flex items-end gap-3">
						<textarea
							id="answer"
							bind:value={draft}
							on:keydown={onKeydown}
							disabled={sending}
							rows="3"
							placeholder={session.your_turn
								? 'Le poste, les missions, l’équipe… Que veux-tu savoir ?'
								: 'Entrée pour envoyer, Maj+Entrée pour aller à la ligne'}
							class="min-w-0 flex-1 resize-none rounded-xl border border-[#a9c5c0] bg-white p-3 text-base leading-normal text-ink placeholder:text-[#6d8783] focus:border-teal-600 focus:outline-none disabled:bg-[#f5f9f8]"
						></textarea>
						<button
							type="button"
							on:click={send}
							disabled={sending || !draft.trim()}
							class="min-h-12 shrink-0 rounded-xl bg-teal-900 px-5 text-[15px] font-semibold text-white disabled:cursor-not-allowed disabled:opacity-40 sm:px-6"
						>
							Envoyer
						</button>
					</div>
					{#if session.your_turn}
						<button
							type="button"
							on:click={noQuestion}
							disabled={sending || !!draft.trim()}
							class="mt-1 min-h-11 text-sm font-semibold text-teal-700 disabled:opacity-40"
						>
							Je n'ai pas d'autre question
						</button>
					{/if}
				</div>
			{/if}
		{:else if !error}
			<div class="flex flex-1 items-center justify-center text-sm text-[#6d8783]">Chargement de l'entretien...</div>
		{/if}
	</div>
{/if}
