<script>
	/** @type {string} */
	export let label;
	export let value = '';
	/** @type {'current-password' | 'new-password'} */
	export let autocomplete = 'new-password';
	export let placeholder = '';
</script>

<label class="flex flex-col gap-1.5 text-[13px] font-medium text-teal-900">
	{label}
	<input
		type="password"
		{autocomplete}
		required
		minlength="8"
		bind:value
		{placeholder}
		class="rounded-xl border border-[#e2ede9] bg-[#fafefe] px-3.5 py-2.5 text-sm text-ink placeholder:text-[#93a5a2] focus:border-teal-600 focus:outline-none"
	/>
</label>
