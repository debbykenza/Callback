<script>
	import AuthCard from '$lib/components/AuthCard.svelte';
</script>

<svelte:head>
	<title>Compte supprimé — L’entrevue</title>
</svelte:head>

<AuthCard
	title="Ton compte est supprimé"
	intro="Ton CV, tes offres, tes entretiens et tes fiches ont été effacés de la base de L’entrevue."
>
	<a slot="footer" href="/" class="font-semibold text-teal-700">Retour à l'accueil</a>
</AuthCard>
