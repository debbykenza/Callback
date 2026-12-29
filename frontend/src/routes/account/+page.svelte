<script>
	import { goto } from '$app/navigation';
	import { changePassword, deleteAccount } from '$lib/api.js';
	import { auth } from '$lib/auth.js';
	import CvLibrary from '$lib/components/CvLibrary.svelte';
	import PasswordField from '$lib/components/PasswordField.svelte';

	let currentPassword = '';
	let newPassword = '';
	let newPasswordConfirm = '';
	let saving = false;
	let saved = false;
	/** @type {string | null} */
	let passwordError = null;

	let confirmingDelete = false;
	let deletePassword = '';
	let deleting = false;
	/** @type {string | null} */
	let deleteError = null;

	async function onChangePassword() {
		if (saving) return;
		saved = false;
		passwordError = null;
		if (newPassword !== newPasswordConfirm) {
			passwordError = 'Les mots de passe ne correspondent pas.';
			return;
		}
		saving = true;
		try {
			const data = await changePassword(currentPassword, newPassword);
			auth.setSession(data.access_token, data.user);
			currentPassword = newPassword = newPasswordConfirm = '';
			saved = true;
		} catch (e) {
			passwordError = e.message ?? "Une erreur s'est produite.";
		} finally {
			saving = false;
		}
	}

	function cancelDelete() {
		confirmingDelete = false;
		deletePassword = '';
		deleteError = null;
	}

	async function onDelete() {
		if (deleting) return;
		deleting = true;
		deleteError = null;
		try {
			await deleteAccount(deletePassword);
			// On quitte la page avant d'effacer la session, sinon la garde du layout menerait au login.
			await goto('/account/deleted', { replaceState: true });
			auth.clear();
		} catch (e) {
			deleteError = e.message ?? "Une erreur s'est produite.";
			deleting = false;
		}
	}
</script>

<svelte:head>
	<title>Mon compte — L’entrevue</title>
</svelte:head>

<div class="mx-auto max-w-2xl px-6 py-10 sm:px-10">
	<h1 class="font-display text-3xl font-bold tracking-tight text-teal-900">Mon compte</h1>

	<section class="mt-8 rounded-2xl border border-[#dde9e7] bg-white p-6">
		<h2 class="font-display text-lg font-bold text-teal-900">Mes informations</h2>
		<dl class="mt-4 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-[8rem_1fr]">
			<dt class="text-[#6d8783]">Prénom</dt>
			<dd class="break-words font-medium">{$auth.user?.name || 'Non renseigné'}</dd>
			<dt class="text-[#6d8783]">Email</dt>
			<dd class="break-words font-medium">{$auth.user?.email ?? ''}</dd>
		</dl>
		<p class="mt-4 text-[13.5px] text-[#6d8783]">
			<a href="/privacy" class="font-semibold text-teal-700">Voir ce que L’entrevue fait de tes données</a>
		</p>
	</section>

	<CvLibrary />

	<section class="mt-6 rounded-2xl border border-[#dde9e7] bg-white p-6">
		<h2 class="font-display text-lg font-bold text-teal-900">Changer de mot de passe</h2>
		<p class="mt-1 text-[13.5px] text-[#6d8783]">Tes autres appareils seront déconnectés.</p>
		{#if passwordError}
			<div role="alert" class="mt-4 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-[13px] text-red-800">
				{passwordError}
			</div>
		{/if}
		{#if saved}
			<div role="status" class="mt-4 rounded-xl border border-teal-100 bg-teal-50 px-3.5 py-2.5 text-[13px] text-teal-900">
				Mot de passe changé.
			</div>
		{/if}
		<form class="mt-4 flex max-w-sm flex-col gap-3.5" on:submit|preventDefault={onChangePassword}>
			<PasswordField label="Mot de passe actuel" autocomplete="current-password" bind:value={currentPassword} />
			<PasswordField label="Nouveau mot de passe" bind:value={newPassword} placeholder="8 caractères minimum" />
			<PasswordField label="Confirmer le nouveau mot de passe" bind:value={newPasswordConfirm} />
			<button
				type="submit"
				disabled={saving}
				class="mt-1 self-start rounded-xl bg-teal-900 px-5 py-2.5 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:opacity-40"
			>
				{saving ? 'Enregistrement...' : 'Changer le mot de passe'}
			</button>
		</form>
	</section>

	<section class="mt-6 rounded-2xl border border-red-200 bg-white p-6">
		<h2 class="font-display text-lg font-bold text-red-800">Supprimer mon compte</h2>
		<p class="mt-1 text-[13.5px] leading-relaxed text-[#45605c]">
			Ton compte, tes CV, tes offres, tes entretiens et tes fiches seront effacés tout de suite. Tu ne pourras pas les
			récupérer.
		</p>
		{#if confirmingDelete}
			{#if deleteError}
				<div role="alert" class="mt-4 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-[13px] text-red-800">
					{deleteError}
				</div>
			{/if}
			<form class="mt-4 flex max-w-sm flex-col gap-3.5" on:submit|preventDefault={onDelete}>
				<PasswordField
					label="Ton mot de passe, pour confirmer"
					autocomplete="current-password"
					bind:value={deletePassword}
				/>
				<div class="flex flex-wrap gap-3">
					<button
						type="submit"
						disabled={deleting}
						class="rounded-xl bg-red-700 px-5 py-2.5 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:opacity-40"
					>
						{deleting ? 'Suppression...' : 'Supprimer définitivement'}
					</button>
					<button
						type="button"
						disabled={deleting}
						on:click={cancelDelete}
						class="rounded-xl border border-[#dde9e7] px-5 py-2.5 text-sm font-semibold text-[#45605c]"
					>
						Annuler
					</button>
				</div>
			</form>
		{:else}
			<button
				type="button"
				on:click={() => (confirmingDelete = true)}
				class="mt-4 rounded-xl border border-red-200 px-5 py-2.5 text-sm font-semibold text-red-800"
			>
				Supprimer mon compte
			</button>
		{/if}
	</section>
</div>
