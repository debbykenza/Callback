<script>
	import Logo from '$lib/components/Logo.svelte';
	import { onMount } from 'svelte';
	import { getHealth } from '$lib/api.js';
	import { site } from '$lib/site.js';

	const PROVIDERS = {
		gemini: 'Gemini, de Google',
		openai: "les modèles d'OpenAI",
		ollama: 'un modèle qui tourne sur le serveur de L’entrevue, sans envoi à un autre service',
		mock: 'un mode de simulation, sans envoi à un autre service'
	};
	let provider = '';

	onMount(async () => {
		try {
			provider = PROVIDERS[(await getHealth()).llm_provider] ?? '';
		} catch {
			// Backend injoignable : le reste de la page suffit.
		}
	});
</script>

<svelte:head>
	<title>Confidentialité — L’entrevue</title>
</svelte:head>

<div class="mx-auto max-w-2xl px-6 py-10">
	<a href="/" class="mb-10 inline-flex items-center gap-2">
		<Logo size="text-[28px]" />
	</a>

	<article class="privacy">
		<h1 class="font-display text-3xl font-bold tracking-tight text-teal-900">Confidentialité</h1>
		<p>
			Pour te faire passer un entretien, L’entrevue garde tes CV, tes offres et tes réponses, et les transmet à une
			intelligence artificielle. Voici le détail.
		</p>

		{#if site.owner || site.contactEmail}
			<h2>Qui est responsable</h2>
			{#if site.owner}
				<p>L’entrevue est édité par {site.owner}.</p>
			{/if}
			{#if site.contactEmail}
				<p>Pour toute question sur tes données : <a href="mailto:{site.contactEmail}">{site.contactEmail}</a>.</p>
			{/if}
		{/if}

		<h2>Ce que L’entrevue enregistre</h2>
		<ul>
			<li><strong>Ton compte</strong> : ton email, ton prénom si tu l'indiques et ton mot de passe, sous une forme chiffrée qui ne permet pas de le relire.</li>
			<li><strong>Tes CV</strong> : leur texte, le nom du fichier, et les compétences et expériences qui en sont tirées. Le PDF lui-même n'est pas conservé. Ils restent dans ton compte pour que tu puisses les réutiliser.</li>
			<li><strong>Tes offres d'emploi</strong> : le texte que tu colles ou qui est lu dans ton PDF ou à partir de ton lien, et ce qui en est tiré (poste, entreprise, compétences), et la comparaison avec ton CV si tu la demandes.</li>
			<li><strong>Tes entretiens</strong> : les réglages choisis, les questions, tes réponses, la fiche récapitulative, les notes et les réponses améliorées. À l'oral, c'est la transcription qui est gardée, pas le son.</li>
		</ul>
		<p>
			Si tu donnes le lien d'une offre, c'est le serveur de L’entrevue qui ouvre la page : le site de l'offre ne reçoit
			ni ton adresse IP, ni les informations de ton compte. Le lien lui-même n'est pas enregistré.
		</p>
		<p>
			Ces données servent uniquement à faire fonctionner le service que tu demandes. Elles ne sont ni vendues, ni
			utilisées pour de la publicité. Les autres utilisateurs ne peuvent pas les voir. La personne qui gère le site peut
			y accéder techniquement.
		</p>

		<h2>Ce qui est envoyé à l'intelligence artificielle</h2>
		{#if provider}
			<p>Pour les entretiens écrits, ce site utilise en ce moment <strong>{provider}</strong>.</p>
		{/if}
		<p>Quand L’entrevue utilise Gemini, Google reçoit :</p>
		<ul>
			<li>le texte de ton CV, y compris les coordonnées qu'il contient ;</li>
			<li>le texte de l'offre ;</li>
			<li>tes réponses et les questions posées ;</li>
			<li>en mode vocal, toujours assuré par Gemini : le son de ton micro pendant l'appel.</li>
		</ul>
		<p>
			L'email et le prénom de ton compte ne sont pas transmis. L'image de ta caméra non plus : elle reste dans ton
			navigateur.
		</p>
		{#if site.geminiPlan === 'payante'}
			<p>
				L’entrevue utilise l'offre payante de Gemini : Google indique ne pas se servir de ces contenus pour améliorer ses
				produits, et les conserver pendant une durée limitée pour détecter les abus.
			</p>
		{:else if site.geminiPlan === 'gratuite'}
			<p>
				L’entrevue utilise l'offre gratuite de Gemini : Google peut se servir de ces contenus pour améliorer ses produits,
				et des personnes peuvent les relire. Retire de ton CV ce que tu ne veux pas partager.
			</p>
		{:else}
			<p>
				Selon l'offre Gemini utilisée, Google peut se servir de ces contenus pour améliorer ses produits, et des
				personnes peuvent les relire. Retire de ton CV ce que tu ne veux pas partager.
			</p>
		{/if}
		<p>
			Google peut traiter ces données hors de l'Union européenne. Ses règles sont dans les
			<a href="https://ai.google.dev/gemini-api/terms" target="_blank" rel="noreferrer">conditions de l'API Gemini</a>.
		</p>

		<h2>La démo sans compte</h2>
		<p>
			Le CV et l'offre de la démo sont fictifs. Tes réponses peuvent être envoyées à Gemini. Elles sont effacées dès que
			la fiche est prête ; si tu abandonnes la démo, elles le sont au lancement d'une autre démo, une fois 24 heures
			passées. Une empreinte de ton adresse IP, et non l'adresse elle-même, limite le nombre d'essais.
		</p>

		<h2>Dans ton navigateur</h2>
		<p>
			L’entrevue garde dans ton navigateur de quoi te laisser connecté, pendant 7 jours au plus. Il n'utilise ni cookie
			publicitaire, ni outil de statistiques. Les polices de caractères sont chargées depuis Google Fonts, qui voit donc
			ton adresse IP.
		</p>

		<h2>Où et combien de temps</h2>
		<p>
			Le site est hébergé par Vercel. Le serveur qui traite tes données est chez Render et la base de données chez Neon,
			tous deux à Francfort, en Allemagne. Tes données sont gardées jusqu'à ce que tu supprimes ton
			compte, ou le CV concerné.
		</p>

		<h2>Supprimer tes données et exercer tes droits</h2>
		<p>
			Dans <a href="/account">Mon compte</a>, tu peux supprimer un CV : son texte et ce qui en a été tiré sont effacés
			tout de suite. Les entretiens déjà passés avec lui restent dans ton historique, avec les questions, tes réponses et
			la fiche, qui peuvent en reprendre des éléments.
		</p>
		<p>
			Tu peux aussi y supprimer ton compte : tes CV, tes offres, tes entretiens et tes
			fiches sont effacés tout de suite de la base de L’entrevue. Cela n'efface pas ce que Google a déjà reçu.
		</p>
		<p>
			{#if site.contactEmail}
				Tu peux aussi demander une copie de tes données, leur correction ou leur effacement à l'adresse de contact
				ci-dessus.
			{:else}
				Tu as aussi le droit de demander une copie de tes données, leur correction ou leur effacement.
			{/if}
			En cas de problème, tu peux t'adresser à la
			<a href="https://www.cnil.fr" target="_blank" rel="noreferrer">CNIL</a>.
		</p>
	</article>
</div>

<style>
	.privacy {
		font-size: 15px;
		line-height: 1.7;
		color: #334c48;
	}
	.privacy h2 {
		margin-top: 2.25rem;
		font-family: 'Space Grotesk', system-ui, sans-serif;
		font-size: 1.2rem;
		font-weight: 700;
		color: #0b3d3a;
	}
	.privacy p,
	.privacy ul {
		margin-top: 0.75rem;
	}
	.privacy ul {
		list-style: disc;
		padding-left: 1.25rem;
	}
	.privacy li {
		margin-top: 0.4rem;
	}
	.privacy a {
		text-decoration: underline;
	}
</style>
