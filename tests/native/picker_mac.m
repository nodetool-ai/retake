// Exercise the production panel configuration and response handling without
// creating an NSApplication, window or modal event loop on a local desktop.
#include <assert.h>
#include "../../app/menu.m"

@interface TestFolderPicker : NSObject
@property(copy) NSString *title, *message, *prompt;
@property BOOL canChooseFiles, canChooseDirectories, canCreateDirectories, allowsMultipleSelection;
@property(retain) NSURL *URL;
@property NSModalResponse response;
@end
@implementation TestFolderPicker
- (NSModalResponse)runModal { return self.response; }
- (void)dealloc {
    [_title release];
    [_message release];
    [_prompt release];
    [_URL release];
    [super dealloc];
}
@end

int main(int argc, char **argv) {
    @autoreleasepool {
        assert(argc == 2);
        NSString *folder = [NSString stringWithUTF8String:argv[1]];
        NSURL *dir = [NSURL fileURLWithPath:folder isDirectory:YES];
        uint8_t bytes[8192];
        TestFolderPicker *picker = [TestFolderPicker new];
        picker.canChooseFiles = picker.allowsMultipleSelection = YES;
        picker.response = NSModalResponseCancel;
        assert(run_export_panel((id)picker, bytes, sizeof bytes) == 0);
        assert(picker.canChooseDirectories && picker.canCreateDirectories);
        assert(!picker.canChooseFiles && !picker.allowsMultipleSelection);
        assert([picker.title isEqualToString:@"Export Song"]);
        picker.response = NSModalResponseOK;
        assert(run_export_panel((id)picker, bytes, sizeof bytes) == -1);
        picker.URL = dir;
        int32_t len = run_export_panel((id)picker, bytes, sizeof bytes);
        assert(len > 0 && len <= sizeof bytes);
        NSString *returned = [[NSString alloc] initWithBytes:bytes length:len encoding:NSUTF8StringEncoding];
        assert([returned.precomposedStringWithCanonicalMapping isEqualToString:folder.precomposedStringWithCanonicalMapping]);
        [returned release];
        assert(run_export_panel((id)picker, bytes, len - 1) == -1);
        [picker release];
        puts("ok   offscreen export panel configuration, cancellation and UTF-8 file URLs");

#ifdef RETAKE_ISOLATED_DESKTOP
        // Also check AppKit's real modal loop on the isolated hosted runner.
        [NSApplication sharedApplication];
        [NSApp setActivationPolicy:NSApplicationActivationPolicyAccessory];
        [NSApp finishLaunching];
        NSOpenPanel *p = [NSOpenPanel openPanel];
        p.directoryURL = dir;
        NSTimer *timer = [NSTimer timerWithTimeInterval:0.75 repeats:YES block:^(NSTimer *t) {
            assert(p.canChooseDirectories && !p.canChooseFiles && !p.allowsMultipleSelection);
            [p cancel:nil];
        }];
        [NSRunLoop.currentRunLoop addTimer:timer forMode:NSModalPanelRunLoopMode];
        [NSRunLoop.currentRunLoop addTimer:timer forMode:NSRunLoopCommonModes];
        assert(run_export_panel(p, bytes, sizeof bytes) == 0);
        [timer invalidate];
        puts("ok   isolated AppKit modal cancellation");
#endif
    }
}
