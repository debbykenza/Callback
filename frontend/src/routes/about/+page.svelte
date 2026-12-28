<script>
	import { auth } from '$lib/auth.js';
	import { site } from '$lib/site.js';
	import ToFill from '$lib/components/ToFill.svelte';

	const STEPS = [
		{
			title: 'Tu donnes ton CV et une offre',
			text: "L'IA relève les compétences demandées par l'offre, et les compétences et expériences de ton CV."
		},
		{
			title: "L'entretien se prépare",
			text: "Callback retient les compétences les plus importantes de l'offre, et cherche dans ton CV le passage qui s'en rapproche le plus pour poser une question concrète."
		},
		{
			title: "Tu réponds, à l'écrit ou à l'oral",
			text: 'La personne qui te reçoit a son propre style. Si une réponse reste vague, elle te demande un exemple précis avant de continuer.'
		},
		{
			title: 'Tu lis ta fiche',
			text: 'Points forts, points à travailler, notes par critère, et une version améliorée de tes réponses. Quand une information manque, elle est laissée à compléter.'
		}
	];

	const TECHNOLOGIES = [
		{ name: 'SvelteKit et Tailwind CSS', role: "Les pages du site et l'écran d'entretien." },
		{ name: 'FastAPI, en Python', role: "Le serveur : comptes, CV, offres et déroulé de l'entretien." },
		{ name: 'PostgreSQL et SQLAlchemy', role: 'La base de données. SQLite suffit pour un essai en local.' },
		{
			name: 'Gemini, OpenAI ou Ollama',
			role: "Le modèle d'IA de l'entretien écrit, choisi dans les réglages du serveur. Un mode simulé permet de lancer le projet sans clé."
		},
		{
			name: 'Recherche par similarité (RAG)',
			role: 'Le CV est découpé en extraits, comparés à chaque compétence pour trouver le plus pertinent.'
		},
		{ name: 'Gemini Live et WebSocket', role: "L'entretien à l'oral, en temps réel, avec un visage animé dessiné en SVG." }
	];
</script>

<svelte:head>
	<title>À propos — Callback</title>
	<meta
		name="description"
		content="Callback fait passer des entretiens d'embauche blancs à partir d'un CV et d'une offre. Le projet, son fonctionnement et ses technologies."
	/>
</svelte:head>

<div class="mx-auto max-w-3xl px-6 py-10 text-[15px] leading-relaxed text-[#334c48]">
	<!-- Une fois connecte, le menu de l'appli (+layout.svelte) prend la place de cet en-tete. -->
	{#if !$auth.token}
		<a href="/" class="mb-10 inline-flex items-center gap-2">
			<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#0d9488" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
				<path d="M4 4v5h5" /><path d="M5.5 9a7 7 0 1 1 1.4 7.5" />
			</svg>
			<span class="font-display text-lg font-bold tracking-tight text-teal-900">Callback</span>
		</a>
	{/if}

	<h1 class="font-display text-3xl font-bold tracking-tight text-teal-900">À propos de Callback</h1>
	<p class="mt-4 max-w-2xl text-[17px]">
		Callback te fait passer un entretien d'embauche blanc à partir de ton CV et de l'offre à laquelle tu postules. Les
		questions portent sur ton parcours, pas sur une liste valable pour tout le monde.
	</p>
	<div class="mt-6 flex flex-wrap gap-3">
		{#if $auth.token}
			<a href="/" class="rounded-lg bg-teal-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-teal-700 hover:text-white">
				Nouvel entretien
			</a>
		{:else}
			<a href="/demo" class="rounded-lg bg-teal-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-teal-700 hover:text-white">
				Essayer sans compte
			</a>
		{/if}
		<a
			href={site.githubUrl}
			target="_blank"
			rel="noreferrer"
			class="rounded-lg border border-[#c9dcd9] bg-white px-5 py-2.5 text-sm font-semibold text-teal-900 hover:border-teal-600"
		>
			Voir le code sur GitHub
		</a>
	</div>

	<section class="mt-12">
		<h2 class="font-display text-xl font-bold text-teal-900">Pourquoi ce projet</h2>
		<p class="mt-3 whitespace-pre-line"><ToFill value={site.projectReason} label="pourquoi Callback a été créé, en une ou deux phrases" /></p>
	</section>

	<section class="mt-12">
		<h2 class="font-display text-xl font-bold text-teal-900">Comment ça marche</h2>
		<ol class="mt-5 space-y-5">
			{#each STEPS as step, i}
				<li class="flex gap-4">
					<span
						class="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-teal-100 text-sm font-semibold text-teal-900"
						aria-hidden="true">{i + 1}</span
					>
					<div>
						<h3 class="font-semibold text-teal-900">{step.title}</h3>
						<p class="mt-1">{step.text}</p>
					</div>
				</li>
			{/each}
		</ol>
	</section>

	<section class="mt-12">
		<h2 class="font-display text-xl font-bold text-teal-900">Les technologies</h2>
		<dl class="mt-4 divide-y divide-[#dde9e7] border-y border-[#dde9e7]">
			{#each TECHNOLOGIES as tech}
				<div class="py-3.5 sm:grid sm:grid-cols-[230px_1fr] sm:gap-6">
					<dt class="font-semibold text-teal-900">{tech.name}</dt>
					<dd class="mt-1 sm:mt-0">{tech.role}</dd>
				</div>
			{/each}
		</dl>
	</section>

	<section class="mt-12">
		<h2 class="font-display text-xl font-bold text-teal-900">Ce qu'il faut savoir</h2>
		<p class="mt-3">
			Les notes et les conseils viennent d'une intelligence artificielle, qui peut se tromper. Ils servent à
			t'entraîner et ne prédisent pas l'avis d'un recruteur. La page
			<a href="/privacy" class="underline">Confidentialité</a> explique ce qui est enregistré et ce qui est envoyé à l'IA.
		</p>
	</section>

	<section class="mt-12 border-t border-[#dde9e7] pt-8">
		<h2 class="font-display text-xl font-bold text-teal-900">Qui a créé Callback</h2>
		<p class="mt-3"><ToFill value={site.owner} label="ton nom" /></p>
		<ul class="mt-3 space-y-2">
			<li>
				GitHub :
				<a href={site.githubUrl} target="_blank" rel="noreferrer" class="break-words underline">{site.githubUrl.replace('https://', '')}</a>
			</li>
			<li>
				LinkedIn :
				{#if site.linkedinUrl}
					<a href={site.linkedinUrl} target="_blank" rel="noreferrer" class="underline">voir le profil</a>
				{:else}
					<ToFill label="lien de ton profil LinkedIn" />
				{/if}
			</li>
		</ul>
	</section>
</div>
