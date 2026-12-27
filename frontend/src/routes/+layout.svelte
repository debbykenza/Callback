<script>
	import '../app.css';
	import { browser } from '$app/environment';
	import { page } from '$app/stores';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/auth.js';

	// Page d'accueil montree aux visiteurs non connectes : '/landing2' (photo) ou '/landing' (sobre).
	const VISITOR_HOME = '/landing2';

	const PUBLIC_ROUTES = [
		'/landing',
		'/demo',
		'/login',
		'/signup',
		'/forgot-password',
		'/reset-password',
		'/privacy',
		'/account/deleted'
	];

	$: pathname = $page.url.pathname;
	$: onHistory = pathname.startsWith('/history');
	$: onAccount = pathname.startsWith('/account');
	$: onSetup = !onHistory && !onAccount;
	$: isPublicRoute = PUBLIC_ROUTES.some((route) => pathname.startsWith(route));

	// Rien n'est affiche tant que la redirection n'est pas faite, pour ne pas montrer l'appli un instant.
	$: awaitingRedirect = !$auth.token && !isPublicRoute;

	$: user = $auth.user;
	$: initial = (user?.name?.trim()?.[0] || user?.email?.[0] || '?').toUpperCase();

	// Garde d'authentification cote client : pas de token -> page d'accueil si on arrive sur « / »,
	// login sur les autres pages de l'appli ; deja connecte -> on ne reste pas sur /login ou /signup.
	$: if (browser) {
		if (!$auth.token && !isPublicRoute) {
			goto(pathname === '/' ? VISITOR_HOME : '/login', { replaceState: true });
		} else if ($auth.token && (pathname === '/login' || pathname === '/signup')) {
			goto('/');
		}
	}

	async function logout() {
		// On quitte la page avant d'effacer la session, sinon la garde ci-dessus renverrait au login.
		await goto(VISITOR_HOME);
		auth.clear();
	}
</script>

<div class="flex min-h-screen flex-col">
	{#if !isPublicRoute && !awaitingRedirect}
		<div class="flex items-center justify-between border-b border-[#dde9e7] bg-white px-6 py-4 sm:px-10">
			<a href="/" class="flex items-center gap-2.5">
				<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#0d9488" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
					<path d="M4 4v5h5" /><path d="M5.5 9a7 7 0 1 1 1.4 7.5" />
				</svg>
				<span class="font-display text-xl font-bold tracking-tight text-teal-900">Callback</span>
			</a>
			<div class="hidden gap-1.5 sm:flex">
				<a
					href="/"
					class="rounded-lg px-4 py-2 text-sm font-semibold"
					class:bg-teal-600={onSetup}
					class:text-white={onSetup}
					class:text-[#45605c]={!onSetup}
				>
					Nouvel entretien
				</a>
				<a
					href="/history"
					class="rounded-lg px-4 py-2 text-sm font-semibold"
					class:bg-teal-600={onHistory}
					class:text-white={onHistory}
					class:text-[#45605c]={!onHistory}
				>
					Historique
				</a>
			</div>
			<div class="flex items-center gap-3">
				<a
					href="/account"
					class="flex h-9 w-9 items-center justify-center rounded-full bg-teal-100 text-sm font-semibold text-teal-900"
					class:ring-2={onAccount}
					class:ring-teal-600={onAccount}
					title={user?.email ?? ''}
					aria-label="Mon compte"
				>
					{initial}
				</a>
				<button
					type="button"
					on:click={logout}
					class="text-[13px] font-medium text-[#6d8783] hover:text-teal-900"
				>
					Se deconnecter
				</button>
			</div>
		</div>
	{/if}

	<main class="flex-1">
		{#if !awaitingRedirect}
			<slot />
		{/if}
	</main>

	{#if !isPublicRoute && !awaitingRedirect}
		<footer class="px-6 py-6 text-center text-[13px] text-[#6d8783]">
			<a href="/privacy" class="text-[#6d8783]">Confidentialité</a>
		</footer>
	{/if}
</div>
