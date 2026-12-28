<script>
	import { goto } from '$app/navigation';
	import { registerUser } from '$lib/api.js';
	import { auth } from '$lib/auth.js';

	let name = '';
	let email = '';
	let password = '';
	let passwordConfirm = '';
	let submitting = false;
	/** @type {string | null} */
	let error = null;

	async function onSubmit() {
		if (submitting) return;
		error = null;

		if (password.length < 8) {
			error = 'Le mot de passe doit contenir au moins 8 caracteres.';
			return;
		}
		if (password !== passwordConfirm) {
			error = 'Les mots de passe ne correspondent pas.';
			return;
		}

		submitting = true;
		try {
			const data = await registerUser(email, password, name);
			auth.setSession(data.access_token, data.user);
			goto('/');
		} catch (e) {
			error = e.message ?? "Une erreur s'est produite.";
		} finally {
			submitting = false;
		}
	}
</script>

<svelte:head>
	<title>Créer un compte — Callback</title>
</svelte:head>

<div class="flex min-h-screen items-center justify-center bg-[#f7fbfa] px-6 py-12">
	<div class="w-full max-w-sm">
		<a href="/" class="mb-8 flex items-center justify-center gap-2">
			<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#0d9488" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
				<path d="M4 4v5h5" /><path d="M5.5 9a7 7 0 1 1 1.4 7.5" />
			</svg>
			<span class="font-display text-lg font-bold tracking-tight text-teal-900">Callback</span>
		</a>

		<div class="rounded-2xl border border-[#dde9e7] bg-white p-7 shadow-sm">
			<h1 class="font-display text-xl font-bold text-teal-900">Cree ton compte</h1>
			<p class="mt-1 text-[13.5px] text-[#6d8783]">Gratuit, sans carte bancaire. Prepare ton premier entretien en quelques minutes.</p>

			{#if error}
				<div class="mt-4 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-[13px] text-red-800">
					{error}
				</div>
			{/if}

			<form class="mt-5 flex flex-col gap-3.5" on:submit|preventDefault={onSubmit}>
				<label class="flex flex-col gap-1.5 text-[13px] font-medium text-teal-900">
					Prenom
					<input
						type="text"
						autocomplete="name"
						bind:value={name}
						placeholder="Kenza"
						class="rounded-xl border border-[#e2ede9] bg-[#fafefe] px-3.5 py-2.5 text-sm text-ink placeholder:text-[#93a5a2] focus:border-teal-600 focus:outline-none"
					/>
				</label>
				<label class="flex flex-col gap-1.5 text-[13px] font-medium text-teal-900">
					Email
					<input
						type="email"
						autocomplete="email"
						required
						bind:value={email}
						placeholder="toi@exemple.com"
						class="rounded-xl border border-[#e2ede9] bg-[#fafefe] px-3.5 py-2.5 text-sm text-ink placeholder:text-[#93a5a2] focus:border-teal-600 focus:outline-none"
					/>
				</label>
				<label class="flex flex-col gap-1.5 text-[13px] font-medium text-teal-900">
					Mot de passe
					<input
						type="password"
						autocomplete="new-password"
						required
						minlength="8"
						bind:value={password}
						placeholder="8 caracteres minimum"
						class="rounded-xl border border-[#e2ede9] bg-[#fafefe] px-3.5 py-2.5 text-sm text-ink placeholder:text-[#93a5a2] focus:border-teal-600 focus:outline-none"
					/>
				</label>
				<label class="flex flex-col gap-1.5 text-[13px] font-medium text-teal-900">
					Confirmer le mot de passe
					<input
						type="password"
						autocomplete="new-password"
						required
						minlength="8"
						bind:value={passwordConfirm}
						placeholder="••••••••"
						class="rounded-xl border border-[#e2ede9] bg-[#fafefe] px-3.5 py-2.5 text-sm text-ink placeholder:text-[#93a5a2] focus:border-teal-600 focus:outline-none"
					/>
				</label>

				<button
					type="submit"
					disabled={submitting}
					class="mt-1.5 flex items-center justify-center gap-2 rounded-xl bg-teal-900 px-6 py-3 text-[14.5px] font-semibold text-white disabled:cursor-not-allowed disabled:opacity-40"
				>
					{submitting ? 'Creation en cours...' : 'Creer un compte gratuit'}
				</button>
				<p class="text-center text-[12.5px] leading-relaxed text-[#6d8783]">
					Ton CV et tes réponses sont transmis à une IA pour préparer l'entretien.
					<a href="/privacy" class="font-semibold text-teal-700">En savoir plus</a>
				</p>
			</form>
		</div>

		<p class="mt-5 text-center text-[13.5px] text-[#6d8783]">
			Deja un compte ?
			<a href="/login" class="font-semibold text-teal-700">Se connecter</a>
		</p>
	</div>
</div>
