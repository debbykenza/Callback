<script>
	import '../app.css';
	import { browser } from '$app/environment';
	import { page } from '$app/stores';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/auth.js';

	// Page d'accueil montree aux visiteurs non connectes. Anciennes versions : '/landing' et '/landing2'.
	const VISITOR_HOME = '/welcome';

	const PUBLIC_ROUTES = [
		'/welcome',
		'/landing',
		'/demo',
		'/login',
		'/signup',
		'/forgot-password',
		'/reset-password',
		'/privacy',
		'/about',
		'/account/deleted'
	];

	$: pathname = $page.url.pathname;
	$: onInterview = pathname.startsWith('/interview');
	$: isPublicRoute = PUBLIC_ROUTES.some((route) => pathname.startsWith(route));

	// Rien n'est affiche tant que la redirection n'est pas faite, pour ne pas montrer l'appli un instant.
	$: awaitingRedirect = !$auth.token && !isPublicRoute;

	// /about est ouverte a tous : un visiteur y voit l'en-tete de la page, un compte connecte le menu.
	$: showMenu = !!$auth.token && (!isPublicRoute || pathname.startsWith('/about'));

	const LINKS = [
		{ href: '/dashboard', label: 'Tableau de bord', short: 'Tableau', icon: 'M4 20V11M10 20V4M16 20v-7M21 20H3' },
		{ href: '/', label: 'Nouvel entretien', short: 'Nouveau', icon: 'M12 5v14M5 12h14' },
		{ href: '/history', label: 'Historique', short: 'Historique', icon: 'M12 7v5l3 2M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0' },
		{ href: '/about', label: 'À propos', short: 'À propos', icon: 'M12 11v5M12 8h.01M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0' }
	];
	const ACCOUNT_LINK = {
		href: '/account',
		short: 'Compte',
		icon: 'M16 8a4 4 0 1 1-8 0 4 4 0 0 1 8 0M4.5 20.5c1-3.6 4-5.5 7.5-5.5s6.5 1.9 7.5 5.5'
	};

	// Une fiche s'ouvre depuis l'historique : c'est lui qui reste marque dans le menu.
	$: current = pathname.startsWith('/summary')
		? '/history'
		: [...LINKS, ACCOUNT_LINK].find(({ href }) => (href === '/' ? pathname === '/' : pathname.startsWith(href)))?.href;

	$: user = $auth.user;
	$: initial = (user?.name?.trim()?.[0] || user?.email?.[0] || '?').toUpperCase();

	// Garde d'authentification cote client : pas de token -> page d'accueil si on arrive sur « / »,
	// login sur les autres pages de l'appli ; deja connecte -> on ne reste pas sur /login ou /signup.
	$: if (browser) {
		if (!$auth.token && !isPublicRoute) {
			goto(pathname === '/' ? VISITOR_HOME : '/login', { replaceState: true });
		} else if ($auth.token && (pathname === '/login' || pathname === '/signup')) {
			goto(pathname === '/login' ? '/dashboard' : '/');
		}
	}

	async function logout() {
		// On quitte la page avant d'effacer la session, sinon la garde ci-dessus renverrait au login.
		await goto(VISITOR_HOME);
		auth.clear();
	}
</script>

<div class="flex min-h-screen flex-col">
	{#if showMenu}
		<header class="flex items-center justify-between gap-4 border-b border-[#dde9e7] bg-white px-5 py-4 sm:px-6 lg:px-10">
			<a href="/dashboard" class="flex items-center gap-2.5" aria-label="Callback, tableau de bord">
				<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#0d9488" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
					<path d="M4 4v5h5" /><path d="M5.5 9a7 7 0 1 1 1.4 7.5" />
				</svg>
				<span class="font-display text-xl font-bold tracking-tight text-teal-900">Callback</span>
			</a>
			<nav class="hidden gap-1 lg:flex" aria-label="Menu principal">
				{#each LINKS as { href, label }}
					<a
						{href}
						aria-current={current === href ? 'page' : undefined}
						class="whitespace-nowrap rounded-lg px-4 py-2 text-sm font-semibold {current === href
							? 'bg-teal-700 text-white hover:text-white'
							: 'text-[#45605c] hover:bg-teal-50'}"
					>
						{label}
					</a>
				{/each}
			</nav>
			<div class="flex items-center gap-3">
				<a
					href="/account"
					class="flex h-10 items-center gap-2 rounded-full border p-1 text-[13px] font-semibold text-teal-900 hover:bg-teal-50 sm:pr-3 {current ===
					'/account'
						? 'border-teal-700 bg-teal-50'
						: 'border-[#cfe0dc]'}"
					title={user?.email ?? ''}
					aria-label="Mon compte"
					aria-current={current === '/account' ? 'page' : undefined}
				>
					<span class="flex h-8 w-8 items-center justify-center rounded-full bg-teal-100">{initial}</span>
					<span class="hidden whitespace-nowrap sm:inline">Mon compte</span>
				</a>
				<button
					type="button"
					on:click={logout}
					class="whitespace-nowrap text-[13px] font-medium text-[#5b7d78] hover:text-teal-900"
				>
					Se déconnecter
				</button>
			</div>
		</header>
	{/if}

	<main class="flex-1">
		{#if !awaitingRedirect}
			<slot />
		{/if}
	</main>

	{#if showMenu}
		<footer class="px-6 py-6 text-center text-[13px] text-[#6d8783]">
			<a href="/privacy" class="text-[#6d8783]">Confidentialité</a>
		</footer>
	{/if}

	<!-- Sur telephone et tablette, le menu reste en bas de l'ecran, sauf pendant l'entretien ou il generait la saisie. -->
	{#if showMenu && !onInterview}
		<nav
			class="sticky bottom-0 z-20 grid grid-cols-5 border-t border-[#dde9e7] bg-white pb-[env(safe-area-inset-bottom)] lg:hidden"
			aria-label="Menu principal"
		>
			{#each [...LINKS, ACCOUNT_LINK] as { href, short, icon }}
				<a
					{href}
					aria-current={current === href ? 'page' : undefined}
					class="flex flex-col items-center gap-1 px-1 py-2.5 text-[11.5px] font-semibold {current === href
						? 'text-teal-700'
						: 'text-[#5b7d78]'}"
				>
					<svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
						<path d={icon} />
					</svg>
					{short}
				</a>
			{/each}
		</nav>
	{/if}
</div>
