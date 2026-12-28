<script>
	/** @type {{skills: {skill: string, status: string, evidence: string, advice: string}[], questions: {question: string, advice: string}[]}} */
	export let match;

	const GROUPS = [
		{ status: 'covered', title: 'Ce que ton CV montre', color: '#0f766e' },
		{ status: 'partial', title: 'À étoffer', color: '#8a5a15' },
		{ status: 'missing', title: 'Absent de ton CV', color: '#a63d2a' }
	];

	$: groups = GROUPS.map((g) => ({ ...g, skills: match.skills.filter((s) => s.status === g.status) })).filter(
		(g) => g.skills.length
	);
	$: covered = match.skills.filter((s) => s.status === 'covered').length;
</script>

<div class="flex flex-col gap-6">
	{#if match.skills.length}
		<p class="text-[14.5px] text-[#334f4b]">
			Ton CV montre <strong class="text-teal-900">{covered} attente{covered > 1 ? 's' : ''} de l'offre sur {match.skills.length}</strong>.
		</p>
	{:else}
		<p class="text-[14.5px] text-[#334f4b]">
			Cette offre ne cite aucune compétence précise à comparer. Voici les questions à préparer.
		</p>
	{/if}

	{#each groups as group (group.status)}
		<section>
			<h3 class="text-[13.5px] font-semibold" style="color:{group.color}">{group.title}</h3>
			<ul class="mt-1 divide-y divide-[#e8f0ee]">
				{#each group.skills as item (item.skill)}
					<li class="py-3">
						<div class="text-[14px] font-semibold text-teal-900">{item.skill}</div>
						{#if item.evidence}
							<p class="mt-1 text-[13px] leading-relaxed text-[#55716d]">Dans ton CV : « {item.evidence} »</p>
						{/if}
						{#if item.advice}
							<p class="mt-1 text-[13.5px] leading-relaxed text-[#334f4b]">{item.advice}</p>
						{/if}
					</li>
				{/each}
			</ul>
		</section>
	{/each}

	{#if match.questions.length}
		<section>
			<h3 class="text-[13.5px] font-semibold text-teal-900">Questions probables</h3>
			<ol class="mt-1 divide-y divide-[#e8f0ee]">
				{#each match.questions as item, i}
					<li class="flex gap-3 py-3">
						<span class="text-[14px] font-semibold tabular-nums text-teal-600">{i + 1}</span>
						<div class="min-w-0">
							<p class="text-[14px] font-medium leading-relaxed text-teal-900">{item.question}</p>
							{#if item.advice}
								<p class="mt-1 text-[13px] leading-relaxed text-[#55716d]">Ce que le recruteur attend : {item.advice}</p>
							{/if}
						</div>
					</li>
				{/each}
			</ol>
		</section>
	{/if}
</div>
