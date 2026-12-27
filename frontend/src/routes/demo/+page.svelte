<script>
	import { onMount, tick } from 'svelte';
	import { getDemo, startDemo, answerDemo } from '$lib/api.js';
	import { auth } from '$lib/auth.js';
	import { personaColor, personaInitial } from '$lib/personas.js';
	import ScoreBar from '$lib/components/ScoreBar.svelte';

	/** @type {any} */
	let demo = null;
	/** @type {'intro' | 'chat' | 'done'} */
	let stage = 'intro';
	/** @type {{role: 'assistant' | 'user', content: string, is_followup?: boolean}[]} */
	let messages = [];
	/** @type {string | null} */
	let demoId = null;
	let answered = 0;
	/** null tant que le serveur n'a pas dit si l'IA participe a cette demo. */
	/** @type {boolean | null} */
	let ai = null;
	/** @type {any} */
	let summary = null;
	let draft = '';
	let sending = false;
	/** @type {string | null} */
	let error = null;
	/** @type {HTMLDivElement} */
	let scrollEl;
	/** @type {HTMLTextAreaElement} */
	let inputEl;

	$: color = demo ? personaColor(demo.persona.id) : '';
	$: questionNumber = demo ? Math.min(answered + 1, demo.question_count) : 1;

	async function load() {
		error = null;
		try {
			demo = await getDemo();
		} catch (e) {
			error = e.message;
		}
	}

	onMount(load);

	async function begin() {
		messages = [{ role: 'assistant', content: demo.question }];
		demoId = null;
		answered = 0;
		ai = null;
		summary = null;
		draft = '';
		error = null;
		stage = 'chat';
		await tick();
		window.scrollTo({ top: 0 });
		inputEl?.focus();
	}

	async function scrollToBottom() {
		await tick();
		if (scrollEl) scrollEl.scrollTop = scrollEl.scrollHeight;
	}

	async function send() {
		const content = draft.trim();
		if (!content || sending) return;
		sending = true;
		error = null;
		const before = messages;
		messages = [...messages, { role: 'user', content }];
		draft = '';
		scrollToBottom();
		try {
			const step = demoId ? await answerDemo(demoId, content, answered) : await startDemo(content);
			demoId = step.id;
			answered = step.answered;
			ai = step.ai;
			if (step.summary) {
				summary = step.summary;
				stage = 'done';
				await tick();
				window.scrollTo({ top: 0 });
			} else {
				messages = [...messages, { role: 'assistant', ...step.question }];
			}
		} catch (e) {
			error = e.message;
			messages = before;
			draft = content;
		} finally {
			sending = false;
		}
		await scrollToBottom();
		inputEl?.focus();
	}

	/** @param {KeyboardEvent} e */
	function onKeydown(e) {
		if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
			e.preventDefault();
			send();
		}
	}
</script>

<svelte:head>
	<title>Démo sans compte — Callback</title>
	<meta name="description" content="Passe un mini-entretien de trois questions avec une recruteuse virtuelle, sans créer de compte." />
</svelte:head>

<div class="min-h-screen bg-[#f5f9f8]">
	<header class="border-b border-[#dde9e7] bg-white">
		<div class="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-4 sm:px-6">
			<a href="/" class="flex items-center gap-2.5">
				<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#0d9488" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
					<path d="M4 4v5h5" /><path d="M5.5 9a7 7 0 1 1 1.4 7.5" />
				</svg>
				<span class="font-display text-xl font-bold tracking-tight text-teal-900">Callback</span>
				<span class="rounded-md bg-teal-100 px-2 py-0.5 text-xs font-semibold text-teal-900">Démo</span>
			</a>
			<a
				href={$auth.token ? '/' : '/signup'}
				class="whitespace-nowrap rounded-lg border border-[#dde9e7] px-3.5 py-2 text-[13px] font-semibold text-teal-900"
			>
				{$auth.token ? 'Mon espace' : 'Créer un compte'}
			</a>
		</div>
	</header>

	<div class="mx-auto max-w-6xl px-4 py-6 sm:px-6 sm:py-8">
		{#if error}
			<div role="alert" class="mb-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
				{error}
				<button type="button" class="ml-1 font-semibold underline" on:click={demo ? begin : load}>
					{demo ? 'Recommencer la démo' : 'Réessayer'}
				</button>
			</div>
		{/if}

		{#if !demo}
			{#if !error}<p class="py-20 text-center text-sm text-[#5b7d78]">Chargement de la démo...</p>{/if}
		{:else if stage === 'intro'}
			<div class="mx-auto max-w-4xl">
				<h1 class="font-display text-3xl font-bold text-teal-900 sm:text-4xl">Passe un mini-entretien, sans compte</h1>
				<p class="mt-3 max-w-2xl text-[15px] leading-relaxed text-[#45605c]">
					Mets-toi à la place de {demo.candidate}, qui postule chez {demo.company}. {demo.persona.name}, la recruteuse
					virtuelle, a lu le CV et l'offre. Elle te pose {demo.question_count} questions, puis tu reçois une fiche.
				</p>
				<div class="mt-6 flex flex-wrap items-center gap-x-5 gap-y-3">
					<button type="button" on:click={begin} class="rounded-xl bg-teal-900 px-6 py-3 text-[15px] font-semibold text-white hover:bg-teal-800">
						Commencer la démo
					</button>
					<span class="text-[13.5px] text-[#5b7d78]">Environ 3 minutes, à l'écrit</span>
				</div>

				<div class="mt-8 grid gap-4 md:grid-cols-2">
					{#each [{ title: 'Le CV', text: demo.cv_text }, { title: "L'offre d'emploi", text: demo.offer_text }] as doc}
						<section class="rounded-2xl border border-[#dde9e7] bg-white p-5">
							<h2 class="font-display text-base font-bold text-teal-900">{doc.title}</h2>
							<p class="mt-3 whitespace-pre-line text-[13.5px] leading-relaxed text-[#3f5c57]">{doc.text}</p>
						</section>
					{/each}
				</div>
				<p class="mt-4 text-[13px] text-[#5b7d78]">{demo.candidate} et {demo.company} sont fictifs.</p>
			</div>
		{:else if stage === 'chat'}
			<div class="grid gap-4 lg:grid-cols-[minmax(0,1fr)_320px]">
				<div class="flex h-[calc(100dvh-140px)] min-h-[420px] flex-col">
					<div class="mb-3 flex items-center justify-between gap-3 rounded-2xl border border-[#dde9e7] bg-white px-4 py-3">
						<div class="flex items-center gap-3">
							<div class="flex h-9 w-9 shrink-0 items-center justify-center rounded-full font-display text-sm font-semibold text-white" style="background:{color}">
								{personaInitial(demo.persona.name)}
							</div>
							<div>
								<div class="text-sm font-semibold text-teal-900">{demo.persona.name}</div>
								<div class="text-xs text-[#5b7d78]">Recruteuse virtuelle, {demo.company}</div>
							</div>
						</div>
						<span class="whitespace-nowrap text-[13px] font-semibold text-teal-900">Question {questionNumber} sur {demo.question_count}</span>
					</div>

					{#if ai === false}
						<p class="mb-3 rounded-xl border border-[#fde3b8] bg-[#fffaf0] px-4 py-2.5 text-[13px] text-[#7a4a10]">
							Démo en mode simplifié : l'IA n'est pas disponible, les questions sont préparées à l'avance.
						</p>
					{/if}

					<div bind:this={scrollEl} aria-live="polite" class="flex-1 space-y-4 overflow-y-auto rounded-2xl border border-[#dde9e7] bg-white p-4 sm:p-5">
						{#each messages as message}
							<div class="flex gap-2.5" class:flex-row-reverse={message.role === 'user'}>
								<div
									class="flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-[11px] font-bold"
									style={message.role === 'assistant' ? `background:${color}; color:white` : 'background:#ccfbf1; color:#0b3d3a'}
								>
									{personaInitial(message.role === 'assistant' ? demo.persona.name : demo.candidate)}
								</div>
								<div
									class="max-w-[82%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed"
									class:bg-[#f0fdfa]={message.role === 'assistant'}
									class:text-[#12201e]={message.role === 'assistant'}
									class:bg-teal-900={message.role === 'user'}
									class:text-white={message.role === 'user'}
								>
									{#if message.is_followup}
										<span class="mb-1 block text-xs font-semibold text-teal-700">Relance</span>
									{/if}
									<span class="whitespace-pre-line break-words">{message.content}</span>
								</div>
							</div>
						{/each}
						{#if sending}
							<p class="text-[13px] text-[#5b7d78]">
								{answered + 1 >= demo.question_count ? 'Préparation de ta fiche...' : `${demo.persona.name} réfléchit...`}
							</p>
						{/if}
					</div>

					<div class="mt-3 flex items-end gap-2 sm:gap-3">
						<textarea
							bind:this={inputEl}
							bind:value={draft}
							on:keydown={onKeydown}
							disabled={sending}
							maxlength={demo.max_answer_chars}
							rows="3"
							aria-label="Ta réponse"
							placeholder="Écris ta réponse..."
							class="min-w-0 flex-1 resize-none rounded-xl border border-[#d3e2de] bg-white p-3 text-base focus:border-teal-600 focus:outline-none disabled:bg-[#f5f9f8] sm:text-sm"
						></textarea>
						<button
							type="button"
							on:click={send}
							disabled={sending || !draft.trim()}
							class="h-[46px] shrink-0 rounded-xl bg-teal-900 px-4 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:opacity-40 sm:px-5"
						>
							Envoyer
						</button>
					</div>
					<div class="mt-2 flex flex-wrap items-center justify-between gap-x-4 gap-y-1 text-xs text-[#5b7d78]">
						<span>Tes réponses peuvent être analysées par une IA externe. N'y mets rien de confidentiel.</span>
						{#if answered === 0 && !sending}
							<button type="button" on:click={() => (draft = demo.example_answer)} class="font-semibold text-teal-700 underline">
								Utiliser une réponse d'exemple
							</button>
						{/if}
					</div>
				</div>

				<aside class="space-y-3">
					{#each [{ title: `Le CV de ${demo.candidate}`, text: demo.cv_text }, { title: "L'offre d'emploi", text: demo.offer_text }] as doc}
						<details class="rounded-2xl border border-[#dde9e7] bg-white p-4">
							<summary class="cursor-pointer text-sm font-semibold text-teal-900">{doc.title}</summary>
							<p class="mt-3 whitespace-pre-line text-[13px] leading-relaxed text-[#3f5c57]">{doc.text}</p>
						</details>
					{/each}
				</aside>
			</div>
		{:else}
			<div class="mx-auto max-w-3xl">
				<h1 class="font-display text-2xl font-bold text-teal-900 sm:text-3xl">Ta fiche</h1>
				<p class="mt-1 text-sm text-[#5b7d78]">{demo.job_title}, {demo.company}</p>

				<div class="mt-5 flex items-start gap-5 rounded-2xl border border-[#dde9e7] bg-white p-5">
					{#if summary.score != null}
						<div class="shrink-0 text-center">
							<div class="font-display text-4xl font-bold text-teal-900">{summary.score}</div>
							<div class="text-xs text-[#5b7d78]">sur 100</div>
						</div>
					{/if}
					<p class="text-[14.5px] leading-relaxed text-[#3f5c57]">{summary.overall_comment}</p>
				</div>

				<div class="mt-4 grid gap-4" class:md:grid-cols-2={summary.strengths.length > 0}>
					{#each [{ title: 'Points forts', items: summary.strengths }, { title: 'À travailler', items: summary.improvements }] as block}
						{#if block.items.length}
							<section class="rounded-2xl border border-[#dde9e7] bg-white p-5">
								<h2 class="font-display text-base font-bold text-teal-900">{block.title}</h2>
								<ul class="mt-3 list-disc space-y-2 pl-4 text-sm leading-relaxed text-[#3f5c57] marker:text-teal-600">
									{#each block.items as item}<li>{item}</li>{/each}
								</ul>
							</section>
						{/if}
					{/each}
				</div>

				{#if summary.criteria.length}
					<section class="mt-4 space-y-4 rounded-2xl border border-[#dde9e7] bg-white p-5">
						<h2 class="font-display text-base font-bold text-teal-900">Évaluation par critère</h2>
						{#each summary.criteria as criterion}<ScoreBar label={criterion.label} value={criterion.value} />{/each}
					</section>
				{/if}

				<section class="mt-6 rounded-2xl bg-teal-900 p-6 text-white">
					<h2 class="font-display text-xl font-bold">Et avec ton CV et ton offre ?</h2>
					<p class="mt-2 max-w-xl text-[14.5px] leading-relaxed text-teal-50">
						Avec un compte, l'entretien est plus long, tu choisis ton recruteur et tu retrouves tes fiches dans ton historique.
					</p>
					<div class="mt-5 flex flex-wrap items-center gap-3">
						<a href={$auth.token ? '/' : '/signup'} class="rounded-xl bg-white px-5 py-3 text-sm font-semibold text-teal-900">
							{$auth.token ? 'Préparer mon entretien' : 'Créer un compte gratuit'}
						</a>
						<button type="button" on:click={begin} class="rounded-xl border border-white/40 px-5 py-3 text-sm font-semibold text-white">
							Refaire la démo
						</button>
					</div>
				</section>
			</div>
		{/if}
	</div>
</div>
