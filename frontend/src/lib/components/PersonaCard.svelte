<script>
	import PersonaAvatar from './PersonaAvatar.svelte';

	/** @type {import('$lib/personas.js').Persona} */
	export let persona;
	/** @type {boolean} */
	export let selected = false;
	/** Ce que ce recruteur fera pendant l'entretien, s'il est choisi. */
	export let role = '';
	/** @type {(id: string) => void} */
	export let onSelect;
</script>

<button
	type="button"
	aria-pressed={selected}
	on:click={() => onSelect(persona.id)}
	class="flex items-center gap-3 rounded-[14px] border-2 bg-white p-3.5 text-left transition-colors focus-visible:outline focus-visible:outline-[3px] focus-visible:outline-offset-2 focus-visible:outline-teal-600 {selected
		? 'border-teal-600'
		: 'border-[#dde9e7] hover:border-[#a9c5c0]'}"
>
	<PersonaAvatar ids={[persona.id]} size={56} />
	<span class="min-w-0 flex-1">
		<span class="block text-[15px] font-semibold text-teal-900">{persona.name}</span>
		<span class="block text-[13px] text-[#55716d]">{persona.tag}</span>
		<span class="block min-h-5 text-[13px] font-semibold text-teal-700">{selected ? role : ''}</span>
	</span>
</button>
