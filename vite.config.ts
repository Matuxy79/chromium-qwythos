import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vite';
import { VitePWA } from 'vite-plugin-pwa';

import { viteStaticCopy } from 'vite-plugin-static-copy';

export default defineConfig({
	plugins: [
		sveltekit(),
		viteStaticCopy({
			targets: [
				{
					src: 'node_modules/onnxruntime-web/dist/*.jsep.*',

					dest: 'wasm'
				}
			]
		}),
		VitePWA({
			registerType: 'autoUpdate',
			injectRegister: 'auto',
			includeAssets: ['favicon.ico', 'favicon.png'],
			manifest: {
				name: 'Qwythos',
				short_name: 'Qwythos',
				description: 'Qwythos is an open, extensible, user-friendly interface for AI that adapts to your workflow.',
				theme_color: '#0d0f14',
				background_color: '#0d0f14',
				display: 'standalone',
				orientation: 'any',
				scope: '/',
				id: '/',
				start_url: '/',
				icons: [
					{
						src: '/static/web-app-manifest-192x192.png',
						sizes: '192x192',
						type: 'image/png',
						purpose: 'any maskable'
					},
					{
						src: '/static/web-app-manifest-512x512.png',
						sizes: '512x512',
						type: 'image/png',
						purpose: 'any maskable'
					}
				],
				share_target: {
					action: '/',
					method: 'GET',
					params: {
						text: 'shared'
					}
				}
			},
			// Service worker: a small app-shell cache, not a mirror of the build.
			//
			// This used to precache `**/*.{js,css,html,ico,png,svg,woff2}` — 4,800+
			// files / ~51 MB (every route chunk, the Kokoro TTS worker, 8.7 MB of
			// emoji SVGs). Every phone downloaded all of it in the background on
			// first visit and again after each deploy, competing with the app
			// for bandwidth, CPU and battery. Its /^\/static/ and /^\/api/
			// runtime rules never matched either: Workbox tests a RegExp against
			// the full URL ("https://…"), so a leading ^\/ can't hit.
			//
			// Now: precache only icons + manifest; navigations are network-first
			// (always the current deploy's shell when online, the last good one
			// offline or on a stalled network); hashed /_app/immutable/ chunks
			// are cached the first time they are actually used.
			workbox: {
				globPatterns: [
					'favicon.{ico,png}',
					'manifest.webmanifest',
					'static/{favicon,favicon-96x96,apple-touch-icon,web-app-manifest-192x192,web-app-manifest-512x512}.{png,ico,svg}'
				],
				navigateFallback: null,
				cleanupOutdatedCaches: true,
				clientsClaim: true,
				skipWaiting: true,
				runtimeCaching: [
					{
						urlPattern: ({ request, url, sameOrigin }) =>
							sameOrigin &&
							request.mode === 'navigate' &&
							!/^\/(api|oauth|ws|ollama|openai|static|docs|health)(\/|$)/.test(url.pathname),
						handler: 'NetworkFirst',
						options: {
							cacheName: 'qwythos-shell',
							networkTimeoutSeconds: 3,
							// Every app route serves the same SPA shell: keep one entry.
							plugins: [
								{
									cacheKeyWillBeUsed: async ({ request }) => new URL('/', request.url).href
								}
							]
						}
					},
					{
						urlPattern: ({ url, sameOrigin }) =>
							sameOrigin && url.pathname.startsWith('/_app/immutable/'),
						handler: 'CacheFirst',
						options: {
							cacheName: 'qwythos-immutable',
							expiration: {
								maxEntries: 400,
								maxAgeSeconds: 60 * 60 * 24 * 30, // 30 days
								purgeOnQuotaError: true
							}
						}
					},
					{
						urlPattern: ({ url, sameOrigin }) =>
							sameOrigin && url.pathname.startsWith('/static/'),
						handler: 'CacheFirst',
						options: {
							cacheName: 'static-assets-cache',
							expiration: {
								maxEntries: 100,
								maxAgeSeconds: 60 * 60 * 24 * 30, // 30 days
								purgeOnQuotaError: true
							}
						}
					},
					{
						urlPattern: ({ url, sameOrigin }) =>
							sameOrigin && /\.(?:png|jpg|jpeg|svg|gif|webp|ico)$/i.test(url.pathname),
						handler: 'CacheFirst',
						options: {
							cacheName: 'image-cache',
							expiration: {
								maxEntries: 60,
								maxAgeSeconds: 60 * 60 * 24 * 30, // 30 days
								purgeOnQuotaError: true
							}
						}
					},
					{
						urlPattern: ({ url, sameOrigin }) =>
							sameOrigin && /\.(?:woff|woff2|ttf|otf|eot)$/i.test(url.pathname),
						handler: 'CacheFirst',
						options: {
							cacheName: 'font-cache',
							expiration: {
								maxEntries: 20,
								maxAgeSeconds: 60 * 60 * 24 * 365 // 1 year
							}
						}
					}
				]
			},
			devOptions: {
				enabled: false
			}
		})
	],
	define: {
		APP_VERSION: JSON.stringify(process.env.npm_package_version),
		APP_BUILD_HASH: JSON.stringify(process.env.APP_BUILD_HASH || 'dev-build')
	},
	build: {
		// Sourcemaps are the single largest memory consumer in the rollup pass and
		// are dead weight in a shipped container. Keep them for local dev builds only.
		sourcemap: process.env.ENV === 'dev'
	},
	worker: {
		format: 'es'
	},
	esbuild: {
		pure: process.env.ENV === 'dev' ? [] : ['console.log', 'console.debug', 'console.error']
	}
});
