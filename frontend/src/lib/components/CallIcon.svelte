<script>
	/** @type {'mic' | 'camera' | 'repeat' | 'text' | 'hangup'} */
	export let name;
	/** Barre l'icone : micro coupe, camera eteinte. */
	export let off = false;
	export let size = 20;

	const PATHS = {
		mic: 'M9 6a3 3 0 0 1 6 0v5a3 3 0 0 1-6 0zM5 11a7 7 0 0 0 14 0M12 18v3',
		camera: 'M6 6h6a3 3 0 0 1 3 3v6a3 3 0 0 1-3 3H6a3 3 0 0 1-3-3V9a3 3 0 0 1 3-3zM15 11l6-3.5v9L15 13',
		repeat: 'M4 4v5h5M5.5 9a7 7 0 1 1 1.4 7.5',
		text: 'M6 5h12a3 3 0 0 1 3 3v8a3 3 0 0 1-3 3H6a3 3 0 0 1-3-3V8a3 3 0 0 1 3-3zM7 14h5M15 14h2M7 10h2M12 10h5',
		hangup:
			'M4 14.5c0-2 3.6-4 8-4s8 2 8 4v1.6c0 .6-.6 1-1.2.8l-3-.8a1 1 0 0 1-.8-1v-1.3a10 10 0 0 0-6 0v1.3a1 1 0 0 1-.8 1l-3 .8c-.6.2-1.2-.2-1.2-.8z'
	};
</script>

<svg
	aria-hidden="true"
	width={size}
	height={size}
	viewBox="0 0 24 24"
	fill="none"
	stroke="currentColor"
	stroke-width="2"
	stroke-linecap="round"
	stroke-linejoin="round"
	class="shrink-0"
>
	<path d={PATHS[name]} />
	{#if off}<path d="M4 4l16 16" />{/if}
</svg>
