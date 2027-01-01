// Native window ordering for interactive sessions.
#import <AppKit/AppKit.h>
#include <stdint.h>

void retake_bg_order_front(void) {
    @autoreleasepool {
        NSWindow *window = NSApp.mainWindow ?: NSApp.windows.firstObject;
        if (window.miniaturized) [window deminiaturize:nil];
        [window makeKeyAndOrderFront:nil];
        [NSApp activateIgnoringOtherApps:YES];
    }
}

// Ordering a visible surface alone can leave it behind the main window.
void retake_bg_front_plugin(const uint8_t *title, uint64_t len) {
    @autoreleasepool {
        NSString *name = [[[NSString alloc] initWithBytes:title length:len encoding:NSUTF8StringEncoding] autorelease];
        for (NSWindow *window in NSApp.windows) {
            if (![window.title isEqualToString:name]) continue;
            if (window.miniaturized) [window deminiaturize:nil];
            [window makeKeyAndOrderFront:nil];
            break;
        }
    }
}

// Available vertical space below the editor's fixed top edge, in logical points.
uint64_t retake_bg_plugin_room(const uint8_t *title, uint64_t len) {
    @autoreleasepool {
        NSString *name = [[[NSString alloc] initWithBytes:title length:len encoding:NSUTF8StringEncoding] autorelease];
        for (NSWindow *window in NSApp.windows) {
            if (![window.title isEqualToString:name] || !window.screen) continue;
            return (uint64_t)MAX(0, NSMaxY(window.frame) - NSMinY(window.screen.visibleFrame));
        }
    }
    return 700;
}
