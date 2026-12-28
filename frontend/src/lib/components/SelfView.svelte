<script>
	/** Image de la camera, affichee seulement ici : elle n'est envoyee nulle part. @type {MediaStream | null} */
	export let stream = null;
	export let initial = '?';

	/** @param {HTMLVideoElement} node @param {MediaStream} source */
	function play(node, source) {
		node.srcObject = source;
		return {
			/** @param {MediaStream} next */
			update: (next) => (node.srcObject = next),
			destroy: () => (node.srcObject = null)
		};
	}
</script>

{#if stream}
	<video
		use:play={stream}
		autoplay
		playsinline
		muted
		aria-label="Ton image à la caméra"
		class="absolute inset-0 h-full w-full -scale-x-100 object-cover"
	></video>
{:else}
	<div class="absolute inset-0 flex flex-col items-center justify-center gap-2 text-[#cfe3df]">
		<span
			aria-hidden="true"
			class="flex h-16 w-16 items-center justify-center rounded-full bg-[#2c5a53] font-display text-[28px] font-bold text-white"
		>
			{initial}
		</span>
		<span class="text-sm">Ta caméra est éteinte</span>
	</div>
{/if}
