<script>
	import { onMount, tick } from 'svelte';
	import { goto } from '$app/navigation';
	import { listPersonas, createOffer, createSession, matchCvOffer } from '$lib/api.js';
	import { isLink } from '$lib/offer.js';
	import { DEFAULT_SETTINGS, settingOption } from '$lib/settings.js';
	import CvPicker from '$lib/components/CvPicker.svelte';
	import OfferInput from '$lib/components/OfferInput.svelte';
	import MatchReport from '$lib/components/MatchReport.svelte';
	import { personaNames } from '$lib/personas.js';
	import PersonaAvatar from '$lib/components/PersonaAvatar.svelte';
	import PersonaCard from '$lib/components/PersonaCard.svelte';
	import SettingsPicker from '$lib/components/SettingsPicker.svelte';

	/** @type {import('$lib/personas.js').Persona[]} */
	let personas = [];
	let jury = false;
	/** Un recruteur, ou deux pour un jury : le premier ouvre l'entretien. @type {string[]} */
	let picked = [];
	let offerText = '';
	let readingOffer = false;
	/** CV choisi parmi ceux du compte. @type {string | null} */
	let cvId = null;
	let uploadingCv = false;
	let submitting = false;
	let settings = { ...DEFAULT_SETTINGS };

	let analyzing = false;
	/** Analyse affichee, avec le CV et l'offre dont elle parle. @type {{cvId: string, text: string, result: any} | null} */
	let analysis = null;
	/** @type {HTMLElement} */
	let analysisEl;
	/** @type {HTMLElement} */
	let errorEl;
	// Gardee si une etape suivante echoue, pour ne pas tout refaire au nouvel essai.
	/** @type {{text: string, id: string} | null} */
	let savedOffer = null;
	/** @type {string | null} */
	let error = null;

	onMount(async () => {
		try {
			personas = (await listPersonas()).filter((p) => !p.retired);
			picked = personas.slice(0, 1).map((p) => p.id);
		} catch (e) {
			error = e.message;
		}
	});

	/** @param {boolean} wanted */
	function setJury(wanted) {
		if (wanted === jury) return;
		jury = wanted;
		const [first] = picked;
		const second = personas.find((p) => p.id !== first)?.id;
		picked = jury && second ? [first, second] : [first];
	}

	/** Dans un jury, un nouveau choix remplace le second ; recliquer sur le second lui fait ouvrir l'entretien. @param {string} id */
	function pick(id) {
		if (!jury) picked = [id];
		else if (picked[1] === id) picked = [id, picked[0]];
		else if (picked[0] !== id) picked = [picked[0], id];
	}

	// Un lien seul n'est pas une offre : il faut d'abord le lire.
	$: hasDocuments = !!cvId && offerText.trim().length > 20 && !isLink(offerText);
	$: busy = submitting || analyzing || readingOffer || uploadingCv;
	$: canSubmit = hasDocuments && picked.length > 0 && !busy;
	// Une analyse ne reste affichee que pour le CV et l'offre en cours.
	$: match = analysis && analysis.cvId === cvId && analysis.text === offerText ? analysis.result : null;

	$: secondRole = settings.difficulty === 'easy' ? 'Prend le relais' : 'Rebondit et relance';
	$: names = personaNames(picked, personas);
	$: [firstName, secondName] = picked.map((id) => personaNames([id], personas));

	/** Envoie l'offre, sauf si elle l'a deja ete, et renvoie son identifiant. @param {string} text */
	async function saveOffer(text) {
		if (savedOffer?.text !== text) savedOffer = { text, id: (await createOffer(text)).id };
		return savedOffer.id;
	}

	/** @param {any} e */
	async function showError(e) {
		error = e.message ?? "Une erreur s'est produite.";
		await tick();
		errorEl?.scrollIntoView({ block: 'center' });
	}

	async function analyze() {
		if (!hasDocuments || busy || !cvId) return;
		analyzing = true;
		error = null;
		const cv = cvId;
		const text = offerText;
		try {
			const offerId = await saveOffer(text);
			analysis = { cvId: cv, text, result: await matchCvOffer(cv, offerId) };
			await tick();
			analysisEl?.scrollIntoView({ block: 'nearest' });
		} catch (e) {
			showError(e);
		} finally {
			analyzing = false;
		}
	}

	/** @param {'visio' | 'ecrit'} mode */
	async function start(mode) {
		if (!canSubmit || !cvId) return;
		submitting = true;
		error = null;
		try {
			const offerId = await saveOffer(offerText);
			const session = await createSession(cvId, offerId, picked, settings);
			goto(`/interview/${session.id}${mode === 'visio' ? '?mode=visio' : ''}`);
		} catch (e) {
			submitting = false;
			showError(e);
		}
	}
</script>

<div class="mx-auto max-w-5xl px-6 py-10 sm:px-10">
	<div class="mb-8">
		<h1 class="font-display text-3xl font-bold tracking-tight text-teal-900">
			Prépare ton prochain entretien
		</h1>
		<p class="mt-2 text-[15px] text-[#55716d]">
			Ajoute l'offre, choisis ton CV et qui sera en face de toi : l'entretien s'adapte à ton profil.
		</p>
	</div>

	{#if error}
		<div bind:this={errorEl} role="alert" class="mb-6 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
			{error}
		</div>
	{/if}

	<div class="mb-8 grid gap-6 md:grid-cols-2">
		<OfferInput bind:text={offerText} bind:reading={readingOffer} />
		<CvPicker bind:selected={cvId} bind:uploading={uploadingCv} />
	</div>

	<section bind:this={analysisEl} class="mb-8 rounded-2xl border border-[#dde9e7] bg-white p-5 sm:p-6">
		<div class="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
			<div class="min-w-0 flex-1 basis-72">
				<h2 class="font-display text-[17px] font-bold text-teal-900">Ton CV face à l'offre</h2>
				<p class="mt-1 text-[13.5px] text-[#55716d]">
					{match
						? "Vérifie que tout est exact : l'analyse ne s'appuie que sur le texte de ton CV."
						: 'Avant de commencer, regarde ce que ton CV montre déjà, ce qui manque et les questions à préparer.'}
				</p>
			</div>
			{#if !match}
				<button
					type="button"
					on:click={analyze}
					disabled={!hasDocuments || busy}
					class="shrink-0 rounded-xl border border-teal-600 bg-white px-5 py-2.5 text-[14px] font-semibold text-teal-700 disabled:cursor-not-allowed disabled:opacity-40"
				>
					{analyzing ? 'Analyse en cours...' : 'Analyser mon CV'}
				</button>
			{/if}
		</div>
		{#if match}
			<div class="mt-5 border-t border-[#e2ede9] pt-5">
				<MatchReport {match} />
			</div>
		{/if}
	</section>

	<section class="mb-8">
		<div class="mb-3 flex flex-wrap items-center justify-between gap-3">
			<h2 class="font-display text-[19px] font-bold text-teal-900">Qui te fait passer l'entretien ?</h2>
			<div class="flex rounded-xl bg-[#e0ecea] p-1">
				{#each [{ value: false, label: 'Un recruteur' }, { value: true, label: 'Un jury de deux' }] as option}
					<button
						type="button"
						aria-pressed={jury === option.value}
						on:click={() => setJury(option.value)}
						class="min-h-11 rounded-[9px] px-5 text-sm font-semibold text-teal-900 focus-visible:outline focus-visible:outline-[3px] focus-visible:outline-teal-600"
						class:bg-white={jury === option.value}
					>
						{option.label}
					</button>
				{/each}
			</div>
		</div>
		<p class="mb-4 text-sm text-[#55716d]">
			{jury
				? "Deux recruteurs se partagent les questions et rebondissent sur ce que tu dis à l'autre."
				: "Une seule personne mène tout l'entretien. Sa voix et son style changent selon ton choix."}
		</p>
		<div class="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
			{#each personas as persona (persona.id)}
				<PersonaCard
					{persona}
					selected={picked.includes(persona.id)}
					role={!jury ? "Mène l'entretien" : picked[0] === persona.id ? "Ouvre l'entretien" : secondRole}
					onSelect={pick}
				/>
			{/each}
		</div>
		<p class="mt-3.5 text-[13.5px] text-[#55716d]">
			Ce sont des recruteurs virtuels : leurs visages ont été créés par une IA.
		</p>
	</section>

	<div class="mb-7">
		<h2 class="mb-1 text-sm font-semibold text-teal-900">Règle ton entretien</h2>
		<p class="mb-3.5 text-[13px] text-[#6d8783]">
			Ces réglages valent à l'écrit comme à l'oral, et sont gardés si tu retentes l'entretien.
		</p>
		<SettingsPicker bind:settings />
	</div>

	{#if picked.length}
		<section class="flex flex-wrap items-center gap-x-7 gap-y-5 rounded-[20px] bg-teal-100 px-6 py-6 sm:px-7">
			<PersonaAvatar ids={picked} size={88} />
			<div class="min-w-0 flex-1 basis-72">
				<h2 class="font-display text-[22px] font-bold leading-tight text-teal-900">
					{names} {jury ? "t'attendent" : "t'attend"}
				</h2>
				<p class="mt-1.5 text-[15px] text-teal-900">
					{#if !jury}
						{firstName} pose toutes les questions.
					{:else if settings.difficulty === 'easy'}
						{firstName} ouvre l'entretien. {secondName} écoute, puis prend le relais.
					{:else}
						{firstName} ouvre l'entretien. {secondName} écoute, puis te relance sur tes réponses.
					{/if}
				</p>
				<p class="mt-1.5 text-sm text-[#2c5752]">
					{submitting
						? 'Préparation de ta première question...'
						: hasDocuments
							? settingOption('duration', settings.duration)?.hint
							: "Ajoute l'offre et ton CV, en haut de la page, pour commencer."}
				</p>
			</div>
			<div class="flex flex-wrap gap-2.5">
				<button
					type="button"
					disabled={!canSubmit}
					on:click={() => start('visio')}
					class="min-h-12 rounded-xl bg-teal-900 px-6 text-[15px] font-semibold text-white disabled:cursor-not-allowed disabled:opacity-40"
				>
					Commencer en visio
				</button>
				<button
					type="button"
					disabled={!canSubmit}
					on:click={() => start('ecrit')}
					class="min-h-12 rounded-xl border border-[#7fb5ad] bg-white px-6 text-[15px] font-semibold text-teal-900 disabled:cursor-not-allowed disabled:opacity-40"
				>
					Commencer à l'écrit
				</button>
			</div>
		</section>
	{/if}
</div>
