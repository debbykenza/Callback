<script>
	import { createEventDispatcher } from 'svelte';
	import { uploadCv } from '$lib/api.js';

	export let uploading = false;
	/** Petit bouton quand une liste de CV est deja affichee, grande zone sinon. */
	export let compact = false;

	const dispatch = createEventDispatcher();
	const MAX_BYTES = 5 * 1024 * 1024;
	let dragging = false;
	/** @type {string | null} */
	let error = null;

	/** @param {File | undefined} file */
	async function send(file) {
		if (!file || uploading) return;
		error = null;
		if (file.type !== 'application/pdf' || file.size > MAX_BYTES) {
			error = 'Choisis un fichier PDF de 5 Mo au plus.';
			return;
		}
		uploading = true;
		try {
			dispatch('added', await uploadCv(file));
		} catch (e) {
			error = e.message ?? "Une erreur s'est produite.";
		} finally {
			uploading = false;
		}
	}

	/** @param {Event} e */
	function onFile(e) {
		const input = /** @type {HTMLInputElement} */ (e.target);
		send(input.files?.[0]);
		input.value = '';
	}

	/** @param {DragEvent} e */
	function onDrop(e) {
		dragging = false;
		send(e.dataTransfer?.files[0]);
	}
</script>

<label
	on:dragover|preventDefault={() => (dragging = true)}
	on:dragleave={() => (dragging = false)}
	on:drop|preventDefault={onDrop}
	class="flex cursor-pointer items-center justify-center gap-2.5 rounded-xl border-[1.5px] border-dashed px-3.5 text-center focus-within:outline focus-within:outline-2 focus-within:outline-teal-600 {compact
		? 'py-3'
		: 'flex-1 flex-col py-7'} {dragging ? 'border-teal-600 bg-teal-50' : 'border-[#b7d4cf] bg-[#fafefe]'}"
>
	{#if !compact}
		<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="#5b8a83" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
			<path d="M7 18a4.6 4.4 0 0 1-1.6-8.9 5.5 5.5 0 0 1 10.6-2.5A4.5 4.5 0 0 1 18 15.5" /><path d="M12 12v7" /><path d="m9 15 3-3 3 3" />
		</svg>
	{/if}
	<span role="status" class="text-[13.5px] font-medium text-[#3f5c57]">
		{uploading ? 'Lecture de ton CV...' : compact ? '+ Ajouter un autre CV (PDF)' : 'Glisse ton CV ici ou clique pour parcourir'}
	</span>
	{#if !compact}
		<span class="text-xs text-[#6d8783]">PDF, 5 Mo max. Il reste dans ton compte pour tes prochaines offres.</span>
	{/if}
	<input id="cv-file" type="file" accept="application/pdf" class="sr-only" disabled={uploading} on:change={onFile} />
</label>

{#if error}
	<p role="alert" class="rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-[13px] text-red-800">{error}</p>
{/if}
