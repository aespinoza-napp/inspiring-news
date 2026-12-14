<?php
/**
 * Plugin Name:       Inspiring News Universe
 * Description:       Shows the Inspiring News Universe on this site, from the files its updater sends, and asks for an update when a post is published or changed.
 * Version:           1.1.0
 * Requires at least: 6.0
 * Requires PHP:      7.4
 * Author:            Inspiring News
 * License:           Apache-2.0
 * License URI:       https://www.apache.org/licenses/LICENSE-2.0
 * Text Domain:       inspiring-news-universe
 *
 * The universe on the site (2026-12-10; docs/decisions/deployment.md, "The
 * universe on the site", in the project's repository). The universe is plain
 * files: a page, its scripts, and its data, exported from the backend that
 * read the site's posts (scripts/publish_universe.py). This plugin:
 *
 * - keeps them under wp-content/uploads/inspiring-universe/: each upload a
 *   release of its own (releases/<id>/), the last three kept, and the photos
 *   in one folder all releases share (images/). Only an administrator's
 *   application password can send them, over the REST API;
 * - shows the current release with the [inspiring_news_universe] shortcode,
 *   in a frame of the page that holds it;
 * - asks for an update when a post is published, changed or taken down: it
 *   starts the GitHub workflow that updates the universe, if a token is set
 *   (Settings > Inspiring News Universe). Without one it does nothing, and the
 *   workflow's daily run brings the change.
 *
 * Nothing here runs a model or a database: the update happens elsewhere.
 * Nothing that could be run is ever written: an upload is refused unless
 * every file has one of the extensions below and a plain name.
 */

defined( 'ABSPATH' ) || exit;

const INU_VERSION  = '1.1.0';
const INU_NS       = 'inspiring-universe/v1';
const INU_FOLDER   = 'inspiring-universe';
const INU_STATE    = 'inspiring_universe_state';
const INU_SETTINGS = 'inspiring_universe_settings';
const INU_LAST     = 'inspiring_universe_last_request';
const INU_EVENT    = 'inspiring_universe_request_update';

// Releases kept, the current one always among them.
const INU_KEEP = 3;

// Seconds between a post's change and the request for an update: several
// changes in a row (Elementor saves often) make one request.
const INU_DELAY = 120;

// What a release may hold, and how much. A release is ~5 MB (the page, its
// scripts and the data); the photos come one by one.
const INU_RELEASE_TYPES = array( 'html', 'js', 'mjs', 'css', 'json', 'svg', 'png', 'webp', 'jpg', 'jpeg', 'gif', 'avif', 'ico', 'txt', 'woff', 'woff2', 'webmanifest', 'xml' );
const INU_PHOTO_TYPES   = array( 'webp', 'jpg', 'jpeg', 'png', 'gif', 'avif' );
const INU_MAX_FILES     = 5000;
const INU_MAX_UNPACKED  = 104857600; // 100 MB
const INU_MAX_PHOTO     = 8388608;   // 8 MB

const INU_RELEASE_ID = '/^[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8}$/';
const INU_PHOTO_NAME = '/^[A-Za-z0-9][A-Za-z0-9._-]{0,120}\.(webp|jpe?g|png|gif|avif)$/';

// ---------------------------------------------------------------------------
// Where the files are
// ---------------------------------------------------------------------------

/** The folder and its address: [ 'dir' => ..., 'url' => ... ]. */
function inu_place() {
	$uploads = wp_upload_dir( null, false );

	return array(
		'dir' => trailingslashit( $uploads['basedir'] ) . INU_FOLDER,
		'url' => set_url_scheme( trailingslashit( $uploads['baseurl'] ) . INU_FOLDER ),
	);
}

function inu_state() {
	$state = get_option( INU_STATE );

	return is_array( $state ) ? $state : array();
}

/** The current release's page, or null when nothing was published yet. */
function inu_release_url() {
	$state = inu_state();

	if ( empty( $state['release'] ) ) {
		return null;
	}

	return inu_place()['url'] . '/releases/' . $state['release'] . '/index.html';
}

/** The folders, with an empty index.html in each so none is ever listed. */
function inu_prepare() {
	$place = inu_place();

	foreach ( array( '', '/releases', '/images' ) as $sub ) {
		$dir = $place['dir'] . $sub;
		if ( ! wp_mkdir_p( $dir ) ) {
			return new WP_Error( 'inu_folder', "Cannot create {$dir}.", array( 'status' => 500 ) );
		}
		if ( ! file_exists( "{$dir}/index.html" ) ) {
			file_put_contents( "{$dir}/index.html", '' );
		}
	}

	return $place;
}

/** glob(), with no match or an error as an empty list. */
function inu_glob( $pattern, $flags = 0 ) {
	$found = glob( $pattern, $flags );

	return is_array( $found ) ? $found : array();
}

/** Removes a folder and what it holds, only ever inside the plugin's own folder. */
function inu_remove( $path ) {
	$root = realpath( inu_place()['dir'] );
	$real = realpath( $path );

	if ( ! $root || ! $real || 0 !== strpos( $real, $root . DIRECTORY_SEPARATOR ) ) {
		return;
	}

	if ( is_file( $real ) || is_link( $real ) ) {
		unlink( $real );
		return;
	}

	$items = new RecursiveIteratorIterator(
		new RecursiveDirectoryIterator( $real, FilesystemIterator::SKIP_DOTS ),
		RecursiveIteratorIterator::CHILD_FIRST
	);

	foreach ( $items as $item ) {
		$item->isDir() && ! $item->isLink() ? rmdir( $item->getPathname() ) : unlink( $item->getPathname() );
	}

	rmdir( $real );
}

/** Writes a file atomically: never half a file where the site serves it. */
function inu_write( $path, $content ) {
	wp_mkdir_p( dirname( $path ) );
	$temporary = $path . '.incoming-' . wp_generate_password( 8, false );

	if ( false === file_put_contents( $temporary, $content ) ) {
		return false;
	}

	return rename( $temporary, $path );
}

// ---------------------------------------------------------------------------
// What may be written
// ---------------------------------------------------------------------------

/**
 * A file of a release, by its path in the zip: plain names only (no hidden
 * file, so never an .htaccess), no way out of the release, and an
 * extension from INU_RELEASE_TYPES (so never anything a server would run).
 */
function inu_safe_entry( $name ) {
	if ( '' === $name || strlen( $name ) > 240 || preg_match( '#[\\\\:\x00]#', $name ) || '/' === $name[0] ) {
		return false;
	}

	foreach ( explode( '/', $name ) as $part ) {
		if ( ! preg_match( '/^[A-Za-z0-9_][A-Za-z0-9._@-]*$/', $part ) ) {
			return false;
		}
	}

	$extension = strtolower( pathinfo( $name, PATHINFO_EXTENSION ) );

	return in_array( $extension, INU_RELEASE_TYPES, true );
}

/** Whether the bytes are an image of the kind the name says. */
function inu_is_photo( $name, $bytes ) {
	$extension = strtolower( pathinfo( $name, PATHINFO_EXTENSION ) );
	$head      = substr( $bytes, 0, 16 );

	switch ( $extension ) {
		case 'webp':
			return 'RIFF' === substr( $head, 0, 4 ) && 'WEBP' === substr( $head, 8, 4 );
		case 'png':
			return "\x89PNG\r\n\x1a\n" === substr( $head, 0, 8 );
		case 'jpg':
		case 'jpeg':
			return "\xFF\xD8\xFF" === substr( $head, 0, 3 );
		case 'gif':
			return 'GIF8' === substr( $head, 0, 4 );
		case 'avif':
			return 'ftyp' === substr( $head, 4, 4 ) && in_array( substr( $head, 8, 4 ), array( 'avif', 'avis' ), true );
	}

	return false;
}

// ---------------------------------------------------------------------------
// The REST API: the updater sends, the site shows
// ---------------------------------------------------------------------------

function inu_can_publish() {
	return current_user_can( 'manage_options' );
}

add_action(
	'rest_api_init',
	function () {
		register_rest_route(
			INU_NS,
			'/state',
			array(
				'methods'             => 'GET',
				'callback'            => 'inu_rest_state',
				'permission_callback' => 'inu_can_publish',
			)
		);
		register_rest_route(
			INU_NS,
			'/photos/(?P<name>[A-Za-z0-9][A-Za-z0-9._-]{0,120})',
			array(
				'methods'             => array( 'POST', 'PUT' ),
				'callback'            => 'inu_rest_photo',
				'permission_callback' => 'inu_can_publish',
			)
		);
		register_rest_route(
			INU_NS,
			'/releases',
			array(
				'methods'             => 'POST',
				'callback'            => 'inu_rest_release',
				'permission_callback' => 'inu_can_publish',
			)
		);
		// For anyone: the current universe, at an address that does not change
		// (the page's frame opens it).
		register_rest_route(
			INU_NS,
			'/open',
			array(
				'methods'             => 'GET',
				'callback'            => 'inu_rest_open',
				'permission_callback' => '__return_true',
			)
		);
	}
);

/** What the updater needs to know before it builds: where things go, and what is there. */
function inu_rest_state() {
	$place = inu_prepare();

	if ( is_wp_error( $place ) ) {
		return $place;
	}

	$photos = array();
	foreach ( inu_glob( $place['dir'] . '/images/*' ) as $file ) {
		$name = basename( $file );
		if ( preg_match( INU_PHOTO_NAME, $name ) ) {
			$photos[] = $name;
		}
	}

	$state = inu_state();

	return array(
		'plugin'      => INU_VERSION,
		'release'     => isset( $state['release'] ) ? $state['release'] : null,
		'meta'        => isset( $state['meta'] ) ? $state['meta'] : null,
		'publishedAt' => isset( $state['publishedAt'] ) ? $state['publishedAt'] : null,
		'releasesUrl' => $place['url'] . '/releases/',
		'imagesUrl'   => $place['url'] . '/images/',
		'openUrl'     => rest_url( INU_NS . '/open' ),
		'photos'      => $photos,
		'uploadMax'   => wp_max_upload_size(),
	);
}

/** One photo, into the folder every release shares. */
function inu_rest_photo( WP_REST_Request $request ) {
	$name  = (string) $request['name'];
	$bytes = $request->get_body();

	if ( ! preg_match( INU_PHOTO_NAME, $name ) ) {
		return new WP_Error( 'inu_photo_name', 'Not a photo name this plugin keeps.', array( 'status' => 422 ) );
	}
	if ( '' === $bytes || strlen( $bytes ) > INU_MAX_PHOTO ) {
		return new WP_Error( 'inu_photo_size', 'A photo is between 1 byte and 8 MB.', array( 'status' => 422 ) );
	}
	if ( ! inu_is_photo( $name, $bytes ) ) {
		return new WP_Error( 'inu_photo_kind', "The file is not the image its name says ({$name}).", array( 'status' => 422 ) );
	}

	$place = inu_prepare();
	if ( is_wp_error( $place ) ) {
		return $place;
	}

	if ( ! inu_write( $place['dir'] . '/images/' . $name, $bytes ) ) {
		return new WP_Error( 'inu_photo_write', 'The photo could not be written.', array( 'status' => 500 ) );
	}

	return array(
		'name'  => $name,
		'bytes' => strlen( $bytes ),
	);
}

/**
 * A release: a zip of the built universe and its data, with release.json
 * saying what it is. Unpacked beside the others, then made the current one
 * in one step, so a reader never sees half of it.
 */
function inu_rest_release( WP_REST_Request $request ) {
	$id = (string) $request->get_param( 'id' );

	if ( ! preg_match( INU_RELEASE_ID, $id ) ) {
		return new WP_Error( 'inu_release_id', 'A release id is <YYYYMMDD>T<HHMMSS>Z-<8 hex>.', array( 'status' => 422 ) );
	}
	if ( ! class_exists( 'ZipArchive' ) ) {
		return new WP_Error( 'inu_zip', 'PHP on this server has no zip extension (ZipArchive): ask the host to enable it.', array( 'status' => 500 ) );
	}

	$place = inu_prepare();
	if ( is_wp_error( $place ) ) {
		return $place;
	}

	$final = $place['dir'] . '/releases/' . $id;
	if ( file_exists( $final ) ) {
		return new WP_Error( 'inu_release_exists', "Release {$id} is already here.", array( 'status' => 409 ) );
	}

	// wp_tempnam lives with the admin's file functions, not loaded for the REST API.
	require_once ABSPATH . 'wp-admin/includes/file.php';
	$file = wp_tempnam( 'inspiring-universe' );
	file_put_contents( $file, $request->get_body() );

	$zip    = new ZipArchive();
	$stage  = $place['dir'] . '/releases/.incoming-' . $id . '-' . wp_generate_password( 6, false );
	$opened = false;

	try {
		// PHP 8 throws on closing an archive that never opened: remember whether it did.
		$opened = true === $zip->open( $file );
		if ( ! $opened ) {
			return new WP_Error( 'inu_release_zip', 'The release is not a zip.', array( 'status' => 422 ) );
		}
		if ( $zip->numFiles > INU_MAX_FILES ) {
			return new WP_Error( 'inu_release_files', 'Too many files in one release.', array( 'status' => 422 ) );
		}

		$total = 0;
		$names = array();

		for ( $i = 0; $i < $zip->numFiles; $i++ ) {
			$entry = $zip->statIndex( $i );
			$name  = $entry['name'];

			if ( '/' === substr( $name, -1 ) ) {
				continue;
			}
			if ( ! inu_safe_entry( $name ) ) {
				return new WP_Error( 'inu_release_entry', "Refused: {$name} (only plain names, and the page's own kinds of file).", array( 'status' => 422 ) );
			}

			$total += (int) $entry['size'];
			if ( $total > INU_MAX_UNPACKED ) {
				return new WP_Error( 'inu_release_size', 'The release is over 100 MB unpacked.', array( 'status' => 422 ) );
			}

			$names[ $name ] = $i;
		}

		foreach ( array( 'index.html', 'data/articles.json', 'data/search.json', 'release.json' ) as $needed ) {
			if ( ! isset( $names[ $needed ] ) ) {
				return new WP_Error( 'inu_release_incomplete', "The release has no {$needed}.", array( 'status' => 422 ) );
			}
		}

		$meta = json_decode( (string) $zip->getFromIndex( $names['release.json'] ), true );
		if ( ! is_array( $meta ) || ( isset( $meta['id'] ) && $meta['id'] !== $id ) ) {
			return new WP_Error( 'inu_release_meta', 'release.json is not this release\'s.', array( 'status' => 422 ) );
		}

		foreach ( $names as $name => $i ) {
			$path = $stage . '/' . $name;
			wp_mkdir_p( dirname( $path ) );
			if ( false === file_put_contents( $path, $zip->getFromIndex( $i ) ) ) {
				return new WP_Error( 'inu_release_write', "Could not write {$name}.", array( 'status' => 500 ) );
			}
		}

		if ( ! rename( $stage, $final ) ) {
			return new WP_Error( 'inu_release_move', 'Could not put the release in place.', array( 'status' => 500 ) );
		}
	} finally {
		if ( $opened ) {
			$zip->close();
		}
		@unlink( $file );
		if ( file_exists( $stage ) ) {
			inu_remove( $stage );
		}
	}

	update_option(
		INU_STATE,
		array(
			'release'     => $id,
			'meta'        => $meta,
			'publishedAt' => gmdate( 'c' ),
		),
		true
	);

	inu_prune( $place );

	return inu_rest_state();
}

/** The last INU_KEEP releases, and the photos one of them names. */
function inu_prune( $place ) {
	$current  = inu_state()['release'];
	$releases = array();
	$keep     = array();

	foreach ( inu_glob( $place['dir'] . '/releases/*', GLOB_ONLYDIR ) as $dir ) {
		$name = basename( $dir );
		if ( preg_match( INU_RELEASE_ID, $name ) ) {
			$releases[] = $name;
		}
	}

	// An upload that died half way leaves a folder nobody needs after an hour.
	foreach ( inu_glob( $place['dir'] . '/releases/.incoming-*', GLOB_ONLYDIR ) as $dir ) {
		if ( filemtime( $dir ) < time() - HOUR_IN_SECONDS ) {
			inu_remove( $dir );
		}
	}

	sort( $releases );
	$kept = array_slice( $releases, -INU_KEEP );
	if ( ! in_array( $current, $kept, true ) ) {
		$kept[] = $current;
	}

	foreach ( $releases as $release ) {
		if ( ! in_array( $release, $kept, true ) ) {
			inu_remove( $place['dir'] . '/releases/' . $release );
		}
	}

	// The photos: only when every kept release says which it shows.
	foreach ( $kept as $release ) {
		$meta = json_decode( (string) @file_get_contents( $place['dir'] . "/releases/{$release}/release.json" ), true );
		if ( ! is_array( $meta ) || ! isset( $meta['photos'] ) || ! is_array( $meta['photos'] ) ) {
			return;
		}
		$keep += array_fill_keys( $meta['photos'], true );
	}

	foreach ( inu_glob( $place['dir'] . '/images/*' ) as $file ) {
		$name = basename( $file );
		if ( preg_match( INU_PHOTO_NAME, $name ) && ! isset( $keep[ $name ] ) ) {
			unlink( $file );
		}
	}
}

/**
 * What a link to the universe may carry on to it: a story, how it is shown
 * (the last month; 1.1.0, 2026-12-14: no more For you, and the last week is
 * the last month) and its language.
 */
function inu_shared( $source ) {
	$shared = array();

	if ( isset( $source['story'] ) && preg_match( '/^[0-9a-f]{16}$/', (string) $source['story'] ) ) {
		$shared['story'] = (string) $source['story'];
	}
	if ( isset( $source['mode'] ) && 'month' === (string) $source['mode'] ) {
		$shared['mode'] = 'month';
	}
	if ( isset( $source['lang'] ) && in_array( (string) $source['lang'], array( 'es', 'en' ), true ) ) {
		$shared['lang'] = (string) $source['lang'];
	}

	return $shared;
}

/**
 * The current release, from an address that never changes: what the page's
 * frame opens, so a page kept by a cache (a plugin's, a CDN's) never points
 * at a release that has since been removed.
 */
function inu_rest_open( WP_REST_Request $request ) {
	$url = inu_release_url();

	if ( ! $url ) {
		return new WP_Error( 'inu_none', 'The universe has not been published here yet.', array( 'status' => 404 ) );
	}

	$response = new WP_REST_Response( null, 302 );
	$response->header( 'Location', add_query_arg( inu_shared( $request->get_query_params() ), $url ) );
	$response->header( 'Cache-Control', 'no-cache, no-store, max-age=0' );

	return $response;
}

// ---------------------------------------------------------------------------
// The page: [inspiring_news_universe]
// ---------------------------------------------------------------------------

add_shortcode(
	'inspiring_news_universe',
	function ( $atts ) {
		$atts = shortcode_atts(
			array(
				'height' => '100vh',
				'title'  => 'Inspiring News Universe',
			),
			$atts,
			'inspiring_news_universe'
		);

		if ( ! inu_release_url() ) {
			return current_user_can( 'manage_options' )
				? '<p><strong>Inspiring News Universe:</strong> nothing has been published here yet (Settings &gt; Inspiring News Universe).</p>'
				: '';
		}

		// Not the release itself: the address that sends to the current one
		// (inu_rest_open). A story linked to (?story=<id> on this page) opens too.
		$url = add_query_arg( inu_shared( wp_unslash( $_GET ) ), rest_url( INU_NS . '/open' ) ); // phpcs:ignore WordPress.Security.NonceVerification

		$height = preg_match( '/^\d+(\.\d+)?(px|vh|svh|dvh|%|em|rem)$/', $atts['height'] ) ? $atts['height'] : '100vh';

		return sprintf(
			'<div class="inspiring-news-universe" style="position:relative;width:100%%;height:%1$s"><iframe src="%2$s" title="%3$s" style="position:absolute;inset:0;width:100%%;height:100%%;border:0" allow="fullscreen"></iframe></div>',
			esc_attr( $height ),
			esc_url( $url ),
			esc_attr( $atts['title'] )
		);
	}
);

// ---------------------------------------------------------------------------
// Asking for an update when a post changes
// ---------------------------------------------------------------------------

function inu_settings() {
	$saved = get_option( INU_SETTINGS );

	return wp_parse_args(
		is_array( $saved ) ? $saved : array(),
		array(
			'repo'     => 'aespinoza-napp/inspiring-news',
			'workflow' => 'universe.yml',
			'ref'      => 'main',
			'token'    => '',
		)
	);
}

function inu_can_ask() {
	$settings = inu_settings();

	return '' !== $settings['token'] && preg_match( '#^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$#', $settings['repo'] );
}

/** A published post was published, changed, or taken down. */
add_action(
	'transition_post_status',
	function ( $new_status, $old_status, $post ) {
		if ( ! ( $post instanceof WP_Post ) || 'post' !== $post->post_type ) {
			return;
		}
		if ( 'publish' !== $new_status && 'publish' !== $old_status ) {
			return;
		}
		if ( wp_is_post_revision( $post ) || wp_is_post_autosave( $post ) ) {
			return;
		}
		if ( inu_can_ask() && ! wp_next_scheduled( INU_EVENT ) ) {
			wp_schedule_single_event( time() + INU_DELAY, INU_EVENT );
		}
	},
	10,
	3
);

add_action( INU_EVENT, 'inu_request_update' );

/** Starts the GitHub workflow that updates the universe. GitHub answers 204. */
function inu_request_update() {
	$settings = inu_settings();

	if ( ! inu_can_ask() ) {
		return array(
			'ok'      => false,
			'message' => 'No GitHub token or repository set.',
		);
	}

	$api      = untrailingslashit( apply_filters( 'inspiring_universe_github_api', 'https://api.github.com' ) );
	$response = wp_remote_post(
		sprintf( '%s/repos/%s/actions/workflows/%s/dispatches', $api, $settings['repo'], rawurlencode( $settings['workflow'] ) ),
		array(
			'timeout' => 15,
			'headers' => array(
				'Accept'               => 'application/vnd.github+json',
				'Authorization'        => 'Bearer ' . $settings['token'],
				'X-GitHub-Api-Version' => '2022-11-28',
				'Content-Type'         => 'application/json',
				'User-Agent'           => 'inspiring-news-universe/' . INU_VERSION,
			),
			'body'    => wp_json_encode( array( 'ref' => $settings['ref'] ) ),
		)
	);

	$code = is_wp_error( $response ) ? 0 : (int) wp_remote_retrieve_response_code( $response );
	$last = array(
		'at'      => gmdate( 'c' ),
		'ok'      => 204 === $code,
		'code'    => $code,
		'message' => is_wp_error( $response )
			? $response->get_error_message()
			: ( 204 === $code ? 'GitHub started the update.' : substr( (string) wp_remote_retrieve_body( $response ), 0, 300 ) ),
	);

	update_option( INU_LAST, $last, false );

	return $last;
}

// ---------------------------------------------------------------------------
// Settings > Inspiring News Universe
// ---------------------------------------------------------------------------

add_action(
	'admin_menu',
	function () {
		add_options_page( 'Inspiring News Universe', 'Inspiring News Universe', 'manage_options', 'inspiring-news-universe', 'inu_settings_page' );
	}
);

add_action(
	'admin_post_inu_save',
	function () {
		if ( ! current_user_can( 'manage_options' ) ) {
			wp_die( 'Not allowed.', 403 );
		}
		check_admin_referer( 'inu_save' );

		$settings = inu_settings();
		$repo     = sanitize_text_field( wp_unslash( $_POST['repo'] ?? '' ) );
		$workflow = sanitize_file_name( wp_unslash( $_POST['workflow'] ?? '' ) );
		$ref      = sanitize_text_field( wp_unslash( $_POST['ref'] ?? '' ) );
		$token    = trim( (string) wp_unslash( $_POST['token'] ?? '' ) );

		$settings['repo']     = preg_match( '#^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$#', $repo ) ? $repo : $settings['repo'];
		$settings['workflow'] = '' !== $workflow ? $workflow : $settings['workflow'];
		$settings['ref']      = '' !== $ref ? $ref : $settings['ref'];

		if ( ! empty( $_POST['forget_token'] ) ) {
			$settings['token'] = '';
		} elseif ( '' !== $token ) {
			$settings['token'] = $token;
		}

		update_option( INU_SETTINGS, $settings, false );
		wp_safe_redirect( admin_url( 'options-general.php?page=inspiring-news-universe&saved=1' ) );
		exit;
	}
);

add_action(
	'admin_post_inu_ask',
	function () {
		if ( ! current_user_can( 'manage_options' ) ) {
			wp_die( 'Not allowed.', 403 );
		}
		check_admin_referer( 'inu_ask' );
		inu_request_update();
		wp_safe_redirect( admin_url( 'options-general.php?page=inspiring-news-universe&asked=1' ) );
		exit;
	}
);

function inu_settings_page() {
	if ( ! current_user_can( 'manage_options' ) ) {
		return;
	}

	$state    = inu_state();
	$meta     = isset( $state['meta'] ) && is_array( $state['meta'] ) ? $state['meta'] : array();
	$settings = inu_settings();
	$last     = get_option( INU_LAST );
	$url      = inu_release_url();
	?>
	<div class="wrap">
		<h1>Inspiring News Universe</h1>

		<h2>On this site</h2>
		<?php if ( $url ) : ?>
			<p>
				Release <code><?php echo esc_html( $state['release'] ); ?></code>, published <?php echo esc_html( $state['publishedAt'] ); ?>:
				<?php echo esc_html( isset( $meta['stories'] ) ? $meta['stories'] : '?' ); ?> stories,
				<?php echo esc_html( isset( $meta['photos'] ) && is_array( $meta['photos'] ) ? count( $meta['photos'] ) : '?' ); ?> photos.
				<a href="<?php echo esc_url( $url ); ?>" target="_blank" rel="noopener">Open it</a>.
			</p>
		<?php else : ?>
			<p>Nothing has been published here yet. The updater sends it (<code>scripts/publish_universe.py</code>, or the GitHub workflow).</p>
		<?php endif; ?>
		<p>To show it, put <code>[inspiring_news_universe]</code> in a page; with Elementor, in a Shortcode widget, on the <em>Elementor Canvas</em> template for the whole screen. <code>[inspiring_news_universe height="80vh"]</code> for less.</p>

		<h2>Update after each publication</h2>
		<p>When a post is published, changed or taken down, the site asks GitHub to run the workflow that updates the universe, <?php echo esc_html( INU_DELAY / 60 ); ?> minutes later (one request for several changes). It needs a fine-grained token with access to that repository only and the permission <em>Actions: read and write</em>.</p>
		<form method="post" action="<?php echo esc_url( admin_url( 'admin-post.php' ) ); ?>">
			<input type="hidden" name="action" value="inu_save" />
			<?php wp_nonce_field( 'inu_save' ); ?>
			<table class="form-table" role="presentation">
				<tr><th scope="row"><label for="inu-repo">Repository</label></th><td><input id="inu-repo" name="repo" class="regular-text" value="<?php echo esc_attr( $settings['repo'] ); ?>" /></td></tr>
				<tr><th scope="row"><label for="inu-workflow">Workflow file</label></th><td><input id="inu-workflow" name="workflow" class="regular-text" value="<?php echo esc_attr( $settings['workflow'] ); ?>" /></td></tr>
				<tr><th scope="row"><label for="inu-ref">Branch</label></th><td><input id="inu-ref" name="ref" class="regular-text" value="<?php echo esc_attr( $settings['ref'] ); ?>" /></td></tr>
				<tr><th scope="row"><label for="inu-token">GitHub token</label></th><td>
					<input id="inu-token" name="token" type="password" class="regular-text" autocomplete="off" placeholder="<?php echo '' !== $settings['token'] ? esc_attr__( 'set; leave empty to keep it', 'inspiring-news-universe' ) : esc_attr__( 'not set', 'inspiring-news-universe' ); ?>" />
					<?php if ( '' !== $settings['token'] ) : ?>
						<label><input type="checkbox" name="forget_token" value="1" /> Forget it</label>
					<?php endif; ?>
				</td></tr>
			</table>
			<?php submit_button( 'Save' ); ?>
		</form>

		<form method="post" action="<?php echo esc_url( admin_url( 'admin-post.php' ) ); ?>">
			<input type="hidden" name="action" value="inu_ask" />
			<?php wp_nonce_field( 'inu_ask' ); ?>
			<?php submit_button( 'Ask for an update now', 'secondary', 'submit', false, inu_can_ask() ? array() : array( 'disabled' => 'disabled' ) ); ?>
		</form>
		<?php if ( is_array( $last ) ) : ?>
			<p>Last request: <?php echo esc_html( $last['at'] ); ?>, <?php echo esc_html( $last['ok'] ? 'started' : 'not started (' . $last['code'] . ')' ); ?>: <?php echo esc_html( $last['message'] ); ?></p>
		<?php endif; ?>
	</div>
	<?php
}
