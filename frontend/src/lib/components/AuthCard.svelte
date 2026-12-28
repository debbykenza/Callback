<script>
	/** @type {string} */
	export let title;
	export let intro = '';
	/** @type {string | null} */
	export let error = null;
</script>

<div class="flex min-h-screen items-center justify-center bg-[#f7fbfa] px-6 py-12">
	<div class="w-full max-w-sm">
		<a href="/" class="mb-8 flex items-center justify-center gap-2">
			<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#0d9488" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
				<path d="M4 4v5h5" /><path d="M5.5 9a7 7 0 1 1 1.4 7.5" />
			</svg>
			<span class="font-display text-lg font-bold tracking-tight text-teal-900">Callback</span>
		</a>

		<div class="rounded-2xl border border-[#dde9e7] bg-white p-7 shadow-sm">
			<h1 class="font-display text-xl font-bold text-teal-900">{title}</h1>
			{#if intro}
				<p class="mt-1 text-[13.5px] text-[#6d8783]">{intro}</p>
			{/if}
			{#if error}
				<div role="alert" class="mt-4 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-[13px] text-red-800">
					{error}
				</div>
			{/if}
			<slot />
		</div>

		<div class="mt-5 text-center text-[13.5px] text-[#6d8783]">
			<slot name="footer" />
		</div>
	</div>
</div>
