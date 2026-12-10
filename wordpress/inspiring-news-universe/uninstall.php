<?php
/**
 * Deleting the plugin removes its settings and the universe's files
 * (wp-content/uploads/inspiring-universe/). Deactivating it removes nothing.
 */

defined( 'WP_UNINSTALL_PLUGIN' ) || exit;

delete_option( 'inspiring_universe_state' );
delete_option( 'inspiring_universe_settings' );
delete_option( 'inspiring_universe_last_request' );
wp_clear_scheduled_hook( 'inspiring_universe_request_update' );

$uploads = wp_upload_dir( null, false );
$folder  = realpath( trailingslashit( $uploads['basedir'] ) . 'inspiring-universe' );
$root    = realpath( $uploads['basedir'] );

if ( $folder && $root && 0 === strpos( $folder, $root . DIRECTORY_SEPARATOR ) ) {
	$items = new RecursiveIteratorIterator(
		new RecursiveDirectoryIterator( $folder, FilesystemIterator::SKIP_DOTS ),
		RecursiveIteratorIterator::CHILD_FIRST
	);
	foreach ( $items as $item ) {
		$item->isDir() && ! $item->isLink() ? rmdir( $item->getPathname() ) : unlink( $item->getPathname() );
	}
	rmdir( $folder );
}
