<script>
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { resetPassword } from '$lib/api.js';
	import { auth } from '$lib/auth.js';
	import AuthCard from '$lib/components/AuthCard.svelte';
	import PasswordField from '$lib/components/PasswordField.svelte';

	/** @type {string | null} null tant que l'adresse n'est pas lue */
	let token = null;
	let password = '';
	let passwordConfirm = '';
	let submitting = false;
	/** @type {string | null} */
	let error = null;

	onMount(() => {
		token = new URLSearchParams(location.hash.slice(1)).get('token') ?? '';
	});

	async function onSubmit() {
		if (submitting || !token) return;
		error = null;
		if (password !== passwordConfirm) {
			error = 'Les mots de passe ne correspondent pas.';
			return;
		}
		submitting = true;
		try {
			const data = await resetPassword(token, password);
			auth.setSession(data.access_token, data.user);
			goto('/', { replaceState: true });
		} catch (e) {
			error = e.message ?? "Une erreur s'est produite.";
		} finally {
			submitting = false;
		}
	}
</script>

<svelte:head>
	<title>Nouveau mot de passe — L’entrevue</title>
</svelte:head>

<AuthCard
	title="Nouveau mot de passe"
	intro={token === '' ? '' : 'Tes autres appareils seront déconnectés.'}
	error={token === '' ? 'Ce lien est incomplet. Demandes-en un nouveau.' : error}
>
	{#if token}
		<form class="mt-5 flex flex-col gap-3.5" on:submit|preventDefault={onSubmit}>
			<PasswordField label="Nouveau mot de passe" bind:value={password} placeholder="8 caractères minimum" />
			<PasswordField label="Confirmer le mot de passe" bind:value={passwordConfirm} />
			<button
				type="submit"
				disabled={submitting}
				class="mt-1.5 rounded-xl bg-teal-900 px-6 py-3 text-[14.5px] font-semibold text-white disabled:cursor-not-allowed disabled:opacity-40"
			>
				{submitting ? 'Enregistrement...' : 'Enregistrer et me connecter'}
			</button>
		</form>
	{/if}

	<a slot="footer" href="/forgot-password" class="font-semibold text-teal-700">Demander un nouveau lien</a>
</AuthCard>
