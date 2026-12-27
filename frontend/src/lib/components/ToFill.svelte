<script>
	/** Valeur de lib/site.js, ou un repere bien visible tant qu'elle est vide. */
	export let value = '';
	/** @type {string} */
	export let label;
</script>

{#if value}{value}{:else}<mark class="rounded bg-amber-700/15 px-1.5 py-0.5 font-medium text-amber-900">[À compléter : {label}]</mark>{/if}
