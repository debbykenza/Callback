<script>
	import { forgotPassword } from '$lib/api.js';
	import AuthCard from '$lib/components/AuthCard.svelte';

	let email = '';
	let sentTo = '';
	let emailEnabled = true;
	let submitting = false;
	/** @type {string | null} */
	let error = null;

	async function onSubmit() {
		if (submitting) return;
		submitting = true;
		error = null;
		try {
			emailEnabled = (await forgotPassword(email)).email_enabled;
			sentTo = email;
		} catch (e) {
			error = e.message ?? "Une erreur s'est produite.";
		} finally {
			submitting = false;
		}
	}
</script>

<svelte:head>
	<title>Mot de passe oublié — L’entrevue</title>
</svelte:head>

<AuthCard
	title={sentTo ? 'Demande enregistrée' : 'Mot de passe oublié'}
	intro={sentTo ? '' : 'Indique ton email : tu recevras un lien pour choisir un nouveau mot de passe.'}
	{error}
>
	{#if sentTo}
		<div role="status" class="mt-3 text-[13.5px] leading-relaxed text-[#45605c]">
			{#if emailEnabled}
				<p>
					Si un compte existe pour <strong class="break-words">{sentTo}</strong>, un lien vient de partir à cette
					adresse. Pense à regarder dans les indésirables.
				</p>
			{:else}
				<p class="rounded-xl border border-amber-700/30 bg-amber-700/10 px-3.5 py-2.5 text-amber-900">
					L'envoi d'emails n'est pas encore configuré sur ce site. Si un compte existe pour
					<strong class="break-words">{sentTo}</strong>, le lien est affiché dans le terminal du backend.
				</p>
			{/if}
			<button type="button" class="mt-4 font-semibold text-teal-700" on:click={() => (sentTo = '')}>
				Essayer une autre adresse
			</button>
		</div>
	{:else}
		<form class="mt-5 flex flex-col gap-3.5" on:submit|preventDefault={onSubmit}>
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
			<button
				type="submit"
				disabled={submitting}
				class="mt-1.5 rounded-xl bg-teal-900 px-6 py-3 text-[14.5px] font-semibold text-white disabled:cursor-not-allowed disabled:opacity-40"
			>
				{submitting ? 'Envoi...' : 'Recevoir le lien'}
			</button>
		</form>
	{/if}

	<a slot="footer" href="/login" class="font-semibold text-teal-700">Retour à la connexion</a>
</AuthCard>
