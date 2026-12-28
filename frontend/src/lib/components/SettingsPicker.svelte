<script>
	import { SETTINGS, settingOption } from '$lib/settings.js';

	/** @type {import('$lib/settings.js').InterviewSettings} */
	export let settings;
</script>

<div class="grid gap-x-8 gap-y-5 rounded-2xl border border-[#dde9e7] bg-white p-5 md:grid-cols-2">
	{#each SETTINGS as setting (setting.key)}
		<fieldset class="min-w-0">
			<legend class="mb-2 text-[13.5px] font-semibold text-teal-900">{setting.title}</legend>
			<div class="flex rounded-xl bg-[#eef5f3] p-1">
				{#each setting.options as option (option.value)}
					<label
						class="flex-1 cursor-pointer whitespace-nowrap rounded-lg px-1.5 py-2 text-center text-[13px] font-medium focus-within:ring-2 focus-within:ring-teal-600 sm:px-3"
						class:bg-white={settings[setting.key] === option.value}
						class:shadow-sm={settings[setting.key] === option.value}
						class:text-teal-900={settings[setting.key] === option.value}
						class:text-[#55716d]={settings[setting.key] !== option.value}
					>
						<input
							type="radio"
							class="sr-only"
							name={setting.key}
							value={option.value}
							bind:group={settings[setting.key]}
						/>
						{option.label}
					</label>
				{/each}
			</div>
			<p class="mt-2 text-[12.5px] text-[#55716d]">{settingOption(setting.key, settings[setting.key])?.hint}</p>
		</fieldset>
	{/each}
</div>
