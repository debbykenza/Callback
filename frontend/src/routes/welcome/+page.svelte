<script>
	// Page d'accueil des visiteurs non connectes (voir VISITOR_HOME dans +layout.svelte).
	// Les exemples viennent de la demo : Camille Morel et Maison Lumen sont fictifs.
	import CallIcon from '$lib/components/CallIcon.svelte';
	import PersonaAvatar from '$lib/components/PersonaAvatar.svelte';
	import ScoreBar from '$lib/components/ScoreBar.svelte';
	import { personaLook, verdict, verdictLabel } from '$lib/personas.js';

	// Memes recruteurs que PERSONAS dans backend/app/models.py, ecrits ici pour que la page
	// s'affiche meme si le backend ne repond pas encore.
	const RECRUITERS = [
		{ id: 'claire', name: 'Claire', title: 'Ressources humaines', tag: 'Bienveillante, structurée' },
		{ id: 'marc', name: 'Marc', title: 'Responsable technique', tag: 'Direct, technique' },
		{ id: 'lea', name: 'Léa', title: 'Chargée de recrutement', tag: 'Style RH, comportemental' },
		{ id: 'jade', name: 'Jade', title: 'Cofondatrice', tag: 'Startup, décontractée' }
	];

	const MATCHES = [
		{
			offer: 'Piloter la refonte du site e-commerce',
			covered: true,
			cv: 'Refonte de deux sites vitrines avec quatre intervenants, livrés en cinq mois',
			question:
				'Je lis que tu as coordonné la refonte de deux sites vitrines avec quatre intervenants : quel était ton rôle exact, et quelle difficulté as-tu dû régler ?'
		},
		{
			offer: 'Suivre le planning et le budget du projet (80 000 €)',
			covered: false,
			cv: 'Aucun budget suivi',
			question:
				"Le poste demande de suivre un budget de 80 000 €, et je ne vois pas cette expérience dans ton CV. Comment t'y prendrais-tu pendant tes premières semaines ?"
		}
	];

	const SETTINGS = [
		{ label: 'Type', value: 'Mixte, RH, technique ou motivation' },
		{ label: 'Durée', value: '10, 20 ou 35 minutes environ' },
		{ label: 'Difficulté', value: "De facile à difficile, jusqu'à deux relances" },
		{ label: 'Langue', value: 'Français ou anglais' }
	];

	const OPINIONS = [
		{
			id: 'claire',
			name: 'Claire',
			score: 78,
			liked: 'Tu expliques clairement comment tu as réparti le travail entre quatre personnes.',
			missed: "Ce qui t'attire chez Maison Lumen en particulier."
		},
		{
			id: 'marc',
			name: 'Marc',
			score: 64,
			liked: 'Tu as testé les sites avant la mise en ligne.',
			missed: 'Une méthode concrète pour suivre un budget.'
		}
	];

	const SCORES = [48, 55, 53, 66, 72];
	const CRITERIA = [
		{ label: 'Structure des réponses', value: 64 },
		{ label: 'Gestion des relances', value: 73 },
		{ label: 'Clarté des réponses', value: 82 }
	];

	const FACTS = [
		{ title: 'Gratuit', text: "Pas de carte bancaire ni d'abonnement." },
		{
			title: 'Ta caméra reste chez toi',
			text: "Ton image s'affiche seulement dans ton navigateur. Elle n'est ni envoyée, ni enregistrée, ni notée."
		},
		{
			title: 'Tes entretiens sont à toi',
			text: 'Les autres utilisateurs ne les voient pas. Une IA traite ton CV et tes réponses, et tu peux tout supprimer.'
		}
	];

	/** @type {('mic' | 'camera' | 'repeat' | 'hangup')[]} */
	const CALL_ICONS = ['mic', 'camera', 'repeat', 'hangup'];

	let jury = ['claire', 'marc'];

	/** Un ou deux recruteurs : un troisieme remplace le plus ancien. @param {string} id */
	function toggle(id) {
		if (!jury.includes(id)) jury = [...jury.slice(-1), id];
		else if (jury.length > 1) jury = jury.filter((other) => other !== id);
	}

	$: names = jury.map((id) => RECRUITERS.find((r) => r.id === id)?.name);

	const WRAP = 'mx-auto max-w-[1200px] px-4 sm:px-6 lg:px-10';
	const TITLE = 'font-display text-[32px] font-semibold leading-[1.06] tracking-tight text-teal-900 text-balance md:text-[42px] lg:text-[50px]';
	const BUTTON = 'inline-flex min-h-[52px] items-center justify-center rounded-xl px-6 text-[17px] font-semibold';
</script>

<svelte:head>
	<title>Callback : entraîne-toi à l'entretien avec ton CV et ton offre</title>
	<meta
		name="description"
		content="Donne ton CV et une offre d'emploi. Des recruteurs virtuels t'interrogent en visio ou à l'écrit, puis te donnent leur avis. Essai gratuit, sans compte."
	/>
</svelte:head>

<div class="bg-white text-[17px] leading-[1.55] text-[#12302c]">
	<div class="bg-teal-900 text-white">
		<header class="{WRAP} flex items-center justify-between gap-4 py-[18px]">
			<a href="/" class="flex min-h-11 items-center gap-2.5 text-white hover:text-white">
				<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="#5fd6c6" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
					<path d="M4 4v5h5" /><path d="M5.5 9a7 7 0 1 1 1.4 7.5" />
				</svg>
				<span class="font-display text-[22px] font-semibold tracking-tight">Callback</span>
			</a>
			<nav class="flex items-center gap-2" aria-label="Menu">
				{#each [['#questions', 'Les questions'], ['#recruteurs', 'Les recruteurs'], ['#bilan', 'Le bilan']] as [href, label]}
					<a {href} class="hidden min-h-11 items-center px-3 text-base text-[#d5ebe7] hover:text-white md:flex">{label}</a>
				{/each}
				<a
					href="/login"
					class="flex min-h-11 items-center whitespace-nowrap rounded-[10px] border border-[#5b8f88] px-4 text-base font-semibold text-white hover:bg-teal-800 hover:text-white"
				>
					Se connecter
				</a>
			</nav>
		</header>

		<div class="{WRAP} grid items-center gap-11 pb-12 pt-8 lg:grid-cols-[1fr_1.35fr] lg:gap-14 xl:grid-cols-[1fr_1.25fr] xl:gap-12 lg:pb-[84px] lg:pt-16">
			<div>
				<h1 class="font-display text-[42px] font-semibold leading-none tracking-[-0.035em] text-balance lg:text-[58px] xl:text-[70px]">
					<span class="inline-block">Entraîne-toi</span> <span class="inline-block">avant ton vrai</span>
					<span class="inline-block">entretien</span>
				</h1>
				<p class="mt-6 max-w-[34em] text-lg leading-normal text-[#d5ebe7] xl:text-xl">
					Donne ton CV et une offre d'emploi. Des recruteurs virtuels t'interrogent, puis te disent ce qui les a convaincus
					et ce qui a manqué.
				</p>
				<div class="mt-8 flex flex-wrap gap-3">
					<a href="/demo" class="{BUTTON} bg-[#f0923f] text-[#1f1003] hover:bg-[#f5a55e] hover:text-[#1f1003]">Essayer sans compte</a>
					<a href="/signup" class="{BUTTON} whitespace-nowrap border border-[#5b8f88] text-white hover:bg-teal-800 hover:text-white">Créer un compte gratuit</a>
				</div>
				<p class="mt-4 text-[15px] text-[#b4d6d0]">L'essai : 3 questions à l'écrit, environ 3 minutes.</p>
			</div>

			<div class="min-w-0">
				<div
					role="img"
					aria-label="Aperçu d'un entretien en visio : Marc pose une question, Claire écoute"
					class="rounded-3xl bg-[#102825] p-2.5 shadow-[0_30px_60px_-20px_#041a18] sm:p-4"
				>
					<div class="flex gap-2.5">
						{#each [{ id: 'claire', name: 'Claire', status: "T'écoute" }, { id: 'marc', name: 'Marc', status: 'Pose sa question', talking: true }] as tile}
							<div
								class="relative min-w-0 flex-1 overflow-hidden rounded-2xl border-4 bg-[#0b1f1c]"
								style="border-color:{tile.talking ? personaLook(tile.id).bright : 'transparent'}"
							>
								<img src="/avatars/{tile.id}-visio.jpg" alt="" class="aspect-square w-full object-cover object-[50%_30%]" />
								{#if tile.talking}
									<div class="absolute right-2 top-2 flex h-8 items-center gap-[3px] rounded-[10px] px-2.5" style="background:{personaLook(tile.id).ink}">
										{#each [8, 16, 22, 12, 18] as height}
											<span class="w-[3px] rounded-sm bg-white" style="height:{height}px"></span>
										{/each}
									</div>
								{/if}
								<div class="px-3.5 pb-2.5 pt-2 leading-tight">
									<div class="text-[15px] font-semibold">{tile.name}</div>
									<div class="mt-0.5 text-[13px] font-medium {tile.talking ? 'text-[#ffd9b0]' : 'text-[#cfe3df]'}">{tile.status}</div>
								</div>
							</div>
						{/each}
					</div>
					<div class="mt-2.5 rounded-2xl bg-[#17332f] px-5 pb-[18px] pt-3.5">
						<div class="text-[15px] font-semibold text-[#f5b177]">Marc</div>
						<p class="mt-0.5 text-[17px] leading-[1.4] xl:text-xl">
							Tu as coordonné la refonte de deux sites avec quatre intervenants. Quel était ton rôle exact ?
						</p>
					</div>
					<div class="mt-3 flex justify-center gap-2.5">
						{#each CALL_ICONS as name}
							<span class="flex h-11 w-12 items-center justify-center rounded-xl {name === 'hangup' ? 'bg-[#c2321f]' : 'bg-[#1f423d]'}">
								<CallIcon {name} size={22} />
							</span>
						{/each}
					</div>
				</div>
				<p class="mt-3.5 text-center text-sm text-[#b4d6d0]">Recruteurs virtuels : leurs visages sont créés par une IA.</p>
			</div>
		</div>
	</div>

	<section id="questions" class="{WRAP} py-16 lg:py-28">
		<div class="mb-10 grid items-end gap-x-14 gap-y-4 lg:grid-cols-[1.3fr_1fr]">
			<h2 class={TITLE}>Ils ont lu ton CV, et ça s'entend</h2>
			<p class="max-w-[32em] text-lg text-[#2b4743]">
				Callback compare l'offre à ton CV. Tu sais avant de commencer ce que tu montres déjà et ce qu'on risque de te demander.
			</p>
		</div>
		{#each MATCHES as match}
			<div class="grid gap-x-12 gap-y-5 border-t border-[#cddeda] py-8 md:grid-cols-[1fr_1.5fr]">
				<dl class="flex flex-col gap-4">
					<div>
						<dt class="text-[15px] font-semibold text-[#4b6661]">L'offre demande</dt>
						<dd class="mt-1">{match.offer}</dd>
					</div>
					<div>
						<dt class="text-[15px] font-semibold {match.covered ? 'text-teal-700' : 'text-[#a2430f]'}">
							{match.covered ? 'Dans le CV de Camille' : 'Absent du CV de Camille'}
						</dt>
						<dd class="mt-1">{match.cv}</dd>
					</div>
				</dl>
				<div class="flex items-start gap-4">
					<PersonaAvatar ids={['claire']} size={52} />
					<p class="font-display text-xl font-medium leading-[1.38] tracking-[-0.01em] text-teal-900 lg:text-[25px]">{match.question}</p>
				</div>
			</div>
		{/each}
		<div class="flex flex-wrap justify-between gap-x-12 gap-y-2.5 border-t border-[#cddeda] pt-6">
			<p class="font-medium">Et si ta réponse reste vague, on te relance, comme en vrai.</p>
			<p class="text-[15px] text-[#4b6661]">Camille et cette offre sont fictives, ce sont celles de l'essai.</p>
		</div>
	</section>

	<section id="recruteurs" class="bg-[#dcefeb]">
		<div class="{WRAP} py-16 lg:py-[104px]">
			<h2 class={TITLE}>Choisis qui sera en face de toi</h2>
			<p class="mb-9 mt-4 max-w-[36em] text-lg text-[#2b4743]">
				Un seul recruteur, ou un jury de deux qui se relaient et rebondissent sur tes réponses. Touche un visage pour composer
				ton jury.
			</p>
			<div class="grid grid-cols-2 gap-3.5 md:grid-cols-4 lg:gap-5">
				{#each RECRUITERS as recruiter (recruiter.id)}
					{@const picked = jury.includes(recruiter.id)}
					<button
						type="button"
						aria-pressed={picked}
						on:click={() => toggle(recruiter.id)}
						class="flex flex-col overflow-hidden rounded-[20px] bg-white text-left outline-offset-8 ring-[#a9cdc6] {picked ? 'ring-4 !ring-teal-600' : 'ring-1'}"
					>
						<img
							src="/avatars/{recruiter.id}-visio.jpg"
							alt="{recruiter.name}, visage créé par une IA"
							loading="lazy"
							class="aspect-square w-full object-cover"
						/>
						<span class="flex flex-col gap-0.5 px-3.5 pb-5 pt-4 lg:px-5">
							<span class="flex flex-wrap items-center justify-between gap-x-2.5">
								<span class="font-display text-[23px] font-semibold text-teal-900">{recruiter.name}</span>
								{#if picked}<span class="text-sm font-semibold text-teal-700">En face de toi</span>{/if}
							</span>
							<span class="text-base font-medium">{recruiter.title}</span>
							<span class="text-[15px] text-[#4b6661]">{recruiter.tag}</span>
						</span>
					</button>
				{/each}
			</div>
			<p aria-live="polite" class="mt-8 font-display text-[22px] font-semibold leading-[1.3] tracking-[-0.015em] text-teal-900 lg:text-[29px]">
				{names.length > 1 ? `${names.join(' et ')} forment ton jury. Chacun donnera sa note.` : `${names[0]} te reçoit en tête-à-tête.`}
			</p>
			<dl class="mt-8 grid gap-x-8 gap-y-6 border-t border-[#a9cdc6] pt-7 sm:grid-cols-2 lg:grid-cols-4">
				{#each SETTINGS as setting}
					<div>
						<dt class="text-[15px] font-semibold text-[#4b6661]">{setting.label}</dt>
						<dd class="mt-1 text-lg font-medium leading-[1.45] text-teal-900">{setting.value}</dd>
					</div>
				{/each}
			</dl>
		</div>
	</section>

	<section id="bilan" class="{WRAP} py-16 lg:py-28">
		<div class="mb-10 grid items-end gap-x-14 gap-y-4 lg:grid-cols-[1.3fr_1fr]">
			<h2 class={TITLE}>Tu sais enfin pourquoi c'est oui ou non</h2>
			<p class="max-w-[32em] text-lg text-[#2b4743]">
				Chaque recruteur donne son avis et sa note. Tes réponses sont ensuite retravaillées, et tu gardes le tout en PDF.
			</p>
		</div>
		<div class="grid gap-5 md:grid-cols-2">
			{#each OPINIONS as opinion (opinion.id)}
				<article class="overflow-hidden rounded-[20px] border border-[#cddeda]">
					<div class="flex items-center gap-3.5 px-5 py-4" style="background:{personaLook(opinion.id).bubble}">
						<PersonaAvatar ids={[opinion.id]} size={60} />
						<div class="min-w-0 flex-1">
							<h3 class="font-display text-[21px] font-semibold text-teal-900">{opinion.name}</h3>
							<div class="text-[15px] font-semibold {verdict(opinion.score) === 'yes' ? 'text-teal-700' : 'text-amber-900'}">
								{verdictLabel(opinion.id, opinion.score)}
							</div>
						</div>
						<div class="font-display text-[44px] font-semibold leading-none text-teal-900">
							{opinion.score}<span class="sr-only"> sur 100</span>
						</div>
					</div>
					<div class="flex flex-col gap-3.5 p-5 text-base text-[#2b4743]">
						<div>
							<h4 class="text-[15px] font-semibold text-teal-700">Ce qui a plu</h4>
							<p>{opinion.liked}</p>
						</div>
						<div>
							<h4 class="text-[15px] font-semibold text-amber-900">Ce qui a manqué</h4>
							<p>{opinion.missed}</p>
						</div>
					</div>
				</article>
			{/each}
		</div>
		<div class="mt-5 grid overflow-hidden rounded-[20px] bg-teal-900 text-[19px] leading-normal text-white md:grid-cols-[1fr_1.4fr]">
			<div class="bg-[#124f4b] p-6 lg:p-9">
				<h3 class="text-base font-semibold text-[#b4d6d0]">Ta réponse</h3>
				<p class="mt-2.5">« Je ferais un tableau et je regarderais les dépenses de temps en temps. »</p>
			</div>
			<div class="p-6 lg:p-9">
				<h3 class="text-base font-semibold text-[#f5b177]">Version plus convaincante</h3>
				<p class="mt-2.5">
					« La première semaine, je découpe les 80 000 € par poste avec l'équipe. Ensuite, je compare chaque semaine le prévu
					et le dépensé, et j'alerte dès <mark class="whitespace-nowrap rounded-[5px] bg-[#ffd9b0] px-1.5 py-px text-[#4a2208]">[ton seuil]</mark> d'écart. »
				</p>
				<p class="mt-3.5 text-base text-[#b4d6d0]">Les passages entre crochets sont à compléter avec tes propres faits.</p>
			</div>
		</div>

		<div class="mt-16 grid items-end gap-x-16 gap-y-10 lg:mt-[104px] lg:grid-cols-2">
			<div>
				<h2 class={TITLE}>Recommence, et regarde ta note bouger</h2>
				<p class="mb-7 mt-4 text-lg text-[#2b4743]">
					Ton tableau de bord garde tous tes entretiens et montre sur quoi tu progresses.
				</p>
				<div class="flex flex-col gap-4">
					{#each CRITERIA as criterion}
						<ScoreBar label={criterion.label} value={criterion.value} />
					{/each}
				</div>
			</div>
			<div>
				<div
					role="img"
					aria-label="Exemple de notes sur cinq entretiens : {SCORES.join(', ')} sur 100"
					class="flex h-60 items-end gap-2 border-b-2 border-teal-900 sm:gap-4"
				>
					{#each SCORES as score, i}
						{@const last = i === SCORES.length - 1}
						<div class="flex min-w-0 flex-1 flex-col items-center gap-2">
							<span class="font-display font-semibold text-teal-900 {last ? 'text-3xl' : 'text-[19px]'}">{score}</span>
							<div class="w-full rounded-t-[10px] {last ? 'bg-[#f0923f]' : 'bg-[#9fcfc7]'}" style="height:{score * 2.6}px"></div>
						</div>
					{/each}
				</div>
				<div class="mt-2.5 flex justify-between text-[15px] text-[#4b6661]"><span>1er entretien</span><span>5e entretien</span></div>
			</div>
		</div>
		<p class="mt-7 text-[15px] text-[#4b6661]">Avis, réponses et notes : exemples inventés pour montrer le bilan.</p>
	</section>

	<section class="border-t border-[#cddeda]" aria-label="Prix et confidentialité">
		<div class="{WRAP} grid gap-x-12 gap-y-8 py-12 md:grid-cols-3 lg:py-[76px]">
			{#each FACTS as fact}
				<div>
					<h3 class="font-display text-[23px] font-semibold leading-tight text-teal-900">{fact.title}</h3>
					<p class="mt-2 text-[#2b4743]">{fact.text}</p>
				</div>
			{/each}
		</div>
	</section>

	<section class="bg-[#f0923f] text-[#1f1003]">
		<div class="{WRAP} flex flex-col justify-between gap-8 py-14 md:flex-row md:items-center lg:py-24">
			<div>
				<h2 class="font-display text-4xl font-semibold leading-[1.06] tracking-tight text-balance lg:text-[60px]">Claire t'attend pour trois questions</h2>
				<p class="mt-4 max-w-[32em] text-[19px]">
					Commence sans compte, avec le CV de Camille. Crée ensuite le tien pour passer l'entretien avec ta propre offre.
				</p>
			</div>
			<div class="flex w-full shrink-0 flex-col gap-3 sm:w-[300px]">
				<a href="/demo" class="{BUTTON} bg-teal-900 text-white hover:bg-teal-800 hover:text-white">Essayer sans compte</a>
				<a href="/signup" class="{BUTTON} border-2 border-[#1f1003] text-[#1f1003] hover:bg-[#f5a55e] hover:text-[#1f1003]">Créer un compte gratuit</a>
				<a href="/login" class="flex min-h-11 items-center justify-center text-base font-medium text-[#1f1003] underline hover:text-[#1f1003]">J'ai déjà un compte</a>
			</div>
		</div>
	</section>

	<footer class="bg-teal-900 text-[#d5ebe7]">
		<div class="{WRAP} flex flex-wrap items-center justify-between gap-x-10 gap-y-3 py-8">
			<span class="font-display text-xl font-semibold text-white">Callback</span>
			<p class="min-w-0 flex-1 basis-72 text-[15px]">Claire, Marc, Léa et Jade n'existent pas : leurs visages sont créés par une IA.</p>
			<div class="flex gap-6">
				<a href="/about" class="flex min-h-11 items-center text-base text-white underline hover:text-white">À propos</a>
				<a href="/privacy" class="flex min-h-11 items-center text-base text-white underline hover:text-white">Confidentialité</a>
			</div>
		</div>
	</footer>
</div>
