<script>
	// Logo de L'entrevue : deux chaises face a face, un pot de fleurs entre elles,
	// et un micro allume pose dans le « u ». Dessin choisi par Keni.
	/** Sur fond fonce : couleurs plus claires. */
	export let dark = false;
	/** Taille du texte, en classe Tailwind. Tout le dessin suit. */
	export let size = 'text-[25px]';

	$: c = {
		menthe: dark ? '#5fd6c6' : '#12877b',
		orange: '#f0923f',
		orangeTexte: dark ? '#f0923f' : '#c2661f',
		fleur: dark ? '#ffe3bd' : '#f0923f',
		coeur: dark ? '#c2661f' : '#ffffff',
		fond: dark ? '#0b3d3a' : '#ffffff',
		tete: dark ? '#ffe3bd' : '#0b3d3a',
		grille: dark ? '#c2661f' : '#8fd8cd'
	};
</script>

<span role="img" aria-label="L’entrevue" class="inline-flex items-center gap-[0.3em] whitespace-nowrap font-logo font-medium leading-none tracking-[-0.025em] {size}">
	<svg viewBox="1 -2 138 74" style="height: 0.74em; width: auto; display: block; flex: none" aria-hidden="true">
	<path d="M8 5v60M8 38h24q5 0 5 5v22" stroke={c.menthe} stroke-width="11.5" stroke-linecap="round" stroke-linejoin="round" fill="none"></path>
	<g transform="translate(53 11.9) scale(0.84)">
	<path d="M20 46V20" stroke={c.menthe} stroke-width="5" stroke-linecap="round"></path>
	<path d="M20 42C9 42 4 35 4 28C14 28 20 33 20 42zM20 42C31 42 36 35 36 28C26 28 20 33 20 42z" fill={c.menthe}></path><circle cx="20.00" cy="6.00" r="5.6" fill={c.fleur}></circle><circle cx="26.66" cy="10.84" r="5.6" fill={c.fleur}></circle><circle cx="24.11" cy="18.66" r="5.6" fill={c.fleur}></circle><circle cx="15.89" cy="18.66" r="5.6" fill={c.fleur}></circle><circle cx="13.34" cy="10.84" r="5.6" fill={c.fleur}></circle><circle cx="20" cy="13" r="4.2" fill={c.coeur}></circle>
	<path d="M9 48h22l-3.2 19.6q-.4 2.4-2.8 2.4H15q-2.4 0-2.8-2.4z" fill={c.orangeTexte}></path>
	<rect x="5" y="43" width="30" height="8.5" rx="3" fill={c.orangeTexte}></rect></g>
	<path transform="translate(40 0)" d="M92 5v60M92 38H68q-5 0-5 5v22" stroke={c.orange} stroke-width="11.5" stroke-linecap="round" stroke-linejoin="round" fill="none"></path></svg><span><span style="color: {c.menthe}">L’entre</span><span style="color: {c.orangeTexte}">v<span style="position: relative; display: inline-block">u
	<svg viewBox="0 0 100 120" style="position: absolute; left: 50%; bottom: 0.13em; height: 1.2em; width: 1em; transform: translateX(-50%); overflow: visible" aria-hidden="true">
	<g transform="translate(45 103) rotate(23)" stroke={c.fond} stroke-width="6" stroke-linejoin="round">
	<path d="M-3.4 0L-5.6 -45H5.6L3.4 0Q0 3.6 -3.4 0z" fill={c.fond}></path>
	<rect x="-12" y="-69" width="24" height="26" rx="12" fill={c.fond}></rect></g>
	<g transform="translate(45 103) rotate(23)">
	<path d="M-3.4 0L-5.6 -45H5.6L3.4 0Q0 3.6 -3.4 0z" fill={c.menthe}></path>
	<rect x="-12" y="-69" width="24" height="26" rx="12" fill={c.tete}></rect><circle cx="-5" cy="-57" r="1.7" fill={c.grille}></circle><circle cx="0" cy="-57" r="1.7" fill={c.grille}></circle><circle cx="5" cy="-57" r="1.7" fill={c.grille}></circle><circle cx="-2.7" cy="-62.5" r="1.7" fill={c.grille}></circle><circle cx="2.7" cy="-62.5" r="1.7" fill={c.grille}></circle>
	<path d="M-11 -50.5H11" stroke={c.grille} stroke-width="3.2"></path></g>
	<g transform="translate(72 40) rotate(-6)" fill="none" stroke={c.orangeTexte} stroke-width="4.5" stroke-linecap="round">
	<path d="M17 -11Q22 0 17 11"></path>
	<path d="M26 -17Q34 0 26 17"></path></g></svg></span>e</span></span></span>
