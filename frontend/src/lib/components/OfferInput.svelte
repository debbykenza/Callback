<script>
	import { readOfferLink, readOfferPdf } from '$lib/api.js';
	import { isLink, siteName } from '$lib/offer.js';

	export let text = '';
	export let reading = false;

	let link = '';
	/** Texte remplace par le dernier import, pour pouvoir y revenir. */
	let previous = '';
	let imported = '';
	let source = '';
	/** @type {string | null} */
	let error = null;

	/** @param {() => Promise<{text: string}>} read @param {string} from */
	async function load(read, from) {
		if (reading) return;
		reading = true;
		error = null;
		try {
			const result = await read();
			previous = isLink(text) ? '' : text;
			text = imported = result.text;
			source = from;
		} catch (e) {
			error = e.message ?? "Une erreur s'est produite.";
		} finally {
			reading = false;
		}
	}

	function readLink() {
		const url = link.trim();
		if (url) load(() => readOfferLink(url), siteName(url));
	}

	/** @param {Event} e */
	function onFile(e) {
		const input = /** @type {HTMLInputElement} */ (e.target);
		const file = input.files?.[0];
		if (file) load(() => readOfferPdf(file), file.name);
		input.value = '';
	}

	/** Un lien colle dans la zone de texte est lu directement. @param {ClipboardEvent} e */
	function onPaste(e) {
		const pasted = e.clipboardData?.getData('text') ?? '';
		if (text.trim() || !isLink(pasted)) return;
		e.preventDefault();
		link = pasted.trim();
		readLink();
	}

	function restore() {
		text = previous;
		imported = previous = '';
	}
</script>

<div class="flex flex-col gap-3 rounded-2xl border border-[#dde9e7] bg-white p-5">
	<div class="flex flex-wrap items-center justify-between gap-2">
		<div class="flex items-center gap-2">
			<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#0d9488" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
				<rect x="4" y="3" width="16" height="18" rx="1" /><path d="M9 8h1M14 8h1M9 12h1M14 12h1M9 16h1M14 16h1" />
			</svg>
			<label for="offer-text" class="text-sm font-semibold text-teal-900">L'offre d'emploi</label>
		</div>
		<label
			class="cursor-pointer rounded-lg border border-[#b7d4cf] px-3 py-1.5 text-[13px] font-semibold text-teal-700 focus-within:outline focus-within:outline-2 focus-within:outline-teal-600 hover:bg-teal-50"
			class:opacity-40={reading}
		>
			Importer un PDF
			<input id="offer-file" type="file" accept="application/pdf" class="sr-only" disabled={reading} on:change={onFile} />
		</label>
	</div>

	<form class="flex gap-2" on:submit|preventDefault={readLink}>
		<input
			type="text"
			inputmode="url"
			autocomplete="off"
			aria-label="Lien de l'offre"
			bind:value={link}
			placeholder="Lien de l'offre : https://..."
			class="min-w-0 flex-1 rounded-xl border border-[#e2ede9] bg-[#fafefe] px-3.5 py-2 text-sm text-ink placeholder:text-[#6d8783] focus:border-teal-600 focus:outline-none"
		/>
		<button
			type="submit"
			disabled={reading || !link.trim()}
			class="shrink-0 rounded-xl border border-teal-600 bg-white px-4 py-2 text-sm font-semibold text-teal-700 disabled:cursor-not-allowed disabled:opacity-40"
		>
			Lire le lien
		</button>
	</form>

	{#if error}
		<p role="alert" class="rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-[13px] text-red-800">{error}</p>
	{/if}

	<textarea
		id="offer-text"
		bind:value={text}
		on:paste={onPaste}
		readonly={reading}
		placeholder="Ou colle ici le texte de l'offre : intitulé, entreprise, compétences demandées, missions..."
		class="min-h-[190px] w-full flex-1 resize-y rounded-xl border border-[#e2ede9] bg-[#fafefe] p-3.5 text-sm leading-relaxed text-ink placeholder:text-[#6d8783] focus:border-teal-600 focus:outline-none"
	></textarea>

	<p role="status" class="text-[13px] text-[#55716d]" class:hidden={!reading && !imported && !isLink(text)}>
		{#if reading}
			Lecture de l'offre...
		{:else if isLink(text)}
			Mets ce lien dans le champ au-dessus, puis clique sur « Lire le lien ».
		{:else if imported}
			Texte lu depuis {source}. Relis-le et retire ce qui ne concerne pas l'offre.
			{#if previous}
				<button type="button" class="font-semibold text-teal-700 underline" on:click={restore}>Remettre mon texte</button>
			{/if}
		{/if}
	</p>
</div>
