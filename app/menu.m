// The menus of Retake in the macOS menu bar: Settings, File, Take and the side panel. The UI
// library makes the App, Edit, View and Window menus; this file adds to them. A click puts a
// command into a queue, and the window loop takes it from there. The codes stand in menu.blood.
#import <AppKit/AppKit.h>
#include <stdint.h>

enum { SETTINGS = 1, EXPORT = 2, PANEL = 3, MAKE = 4, BACK = 5, ADD_TRACK = 6, DEL_TRACK = 7, MIDI_LEARN = 8, MIDI_MAPS = 9, MIXER = 10, TAKE = 1000 };
#define WAITING 16u

static uint64_t waiting[WAITING];
static unsigned first, count;
static NSMenu *takes;
static NSMenuItem *settings, *export_song, *panel;

@interface RetakeMenu : NSObject
- (void)pick:(NSMenuItem *)item;
@end
@implementation RetakeMenu
- (void)pick:(NSMenuItem *)item {
    if (count < WAITING) waiting[(first + count++) % WAITING] = (uint64_t)item.tag;
}
@end
static RetakeMenu *target;

static NSMenuItem *entry(NSString *title, NSInteger tag, NSString *key) {
    NSMenuItem *i = [[NSMenuItem alloc] initWithTitle:title action:@selector(pick:) keyEquivalent:key];
    i.target = target;
    i.tag = tag;
    return [i autorelease];
}

// An upper case key means Cmd and Shift.
static NSMenu *add_menu(NSMenu *bar, NSString *title, NSInteger at) {
    NSMenuItem *top = [[NSMenuItem alloc] init];
    NSMenu *sub = [[NSMenu alloc] initWithTitle:title];
    top.submenu = sub;
    [sub release];
    // This file says which entries are on.
    sub.autoenablesItems = NO;
    [bar insertItem:top atIndex:at];
    [top release];
    return sub;
}

// Call on the main thread, after the window opened. 1 when the menus are there.
uint64_t retake_menu_install(void) {
    @autoreleasepool {
        if (target) return 1;
        NSMenu *bar = NSApp.mainMenu;
        // App, Edit, View, Window.
        if (bar.numberOfItems < 3) return 0;
        NSMenu *app = [bar itemAtIndex:0].submenu, *view = [bar itemAtIndex:2].submenu;
        target = [[RetakeMenu alloc] init];
        settings = entry(@"Settings…", SETTINGS, @",");
        [app insertItem:settings atIndex:0];
        [app insertItem:[NSMenuItem separatorItem] atIndex:1];
        view.autoenablesItems = YES;
        panel = entry(@"Side Panel", PANEL, @"P");
        [view insertItem:panel atIndex:0];
        [view insertItem:[NSMenuItem separatorItem] atIndex:1];
        [view insertItem:entry(@"MIDI Learn", MIDI_LEARN, @"M") atIndex:2];
        [view insertItem:entry(@"MIDI Mappings…", MIDI_MAPS, @"") atIndex:3];
        [view insertItem:[NSMenuItem separatorItem] atIndex:4];
        NSMenuItem *mixer = entry(@"Mixer", MIXER, [NSString stringWithFormat:@"%C", (unichar)NSF3FunctionKey]);
        mixer.keyEquivalentModifierMask = 0;
        [view insertItem:mixer atIndex:2];
        NSMenu *file = add_menu(bar, @"File", 1);
        [file addItem:entry(@"New Track…", ADD_TRACK, @"N")];
        [file addItem:entry(@"Delete Track", DEL_TRACK, @"\b")];
        [file addItem:[NSMenuItem separatorItem]];
        export_song = entry(@"Export Song…", EXPORT, @"E");
        [file addItem:export_song];
        // App, File, Edit, Take, View, Window.
        takes = add_menu(bar, @"Take", 3);
        return 1;
    }
}

static int32_t export_folder_path(NSURL *url, uint8_t *out, uint64_t cap) {
    if (!url.isFileURL) return -1;
    NSData *path = [url.path dataUsingEncoding:NSUTF8StringEncoding];
    if (!path.length || path.length > cap) return -1;
    [path getBytes:out length:path.length];
    return (int32_t)path.length;
}

// Run on the window thread. Only the folder choice is modal, never the WAV render.
static int32_t run_export_panel(NSOpenPanel *panel, uint8_t *out, uint64_t cap) {
    panel.title = @"Export Song";
    panel.message = @"Choose a folder for the exported WAV file.";
    panel.prompt = @"Export";
    panel.canChooseFiles = NO;
    panel.canChooseDirectories = YES;
    panel.canCreateDirectories = YES;
    panel.allowsMultipleSelection = NO;
    NSModalResponse result = [panel runModal];
    if (result == NSModalResponseCancel) return 0;
    return result == NSModalResponseOK ? export_folder_path(panel.URL, out, cap) : -1;
}

int32_t retake_menu_export_folder(uint8_t *out, uint64_t cap) {
    @autoreleasepool {
        return run_export_panel([NSOpenPanel openPanel], out, cap);
    }
}

// The next command, or 0.
uint64_t retake_menu_next(void) {
    if (count == 0) return 0;
    uint64_t c = waiting[first];
    first = (first + 1) % WAITING;
    count--;
    return c;
}

// `on`: a song is open. The mixer has no side panel, so the entry is hidden there.
void retake_menu_state(uint64_t on, uint64_t can_panel, uint64_t panel_open) {
    export_song.enabled = on != 0;
    panel.hidden = can_panel == 0;
    [panel.menu itemAtIndex:1].hidden = can_panel == 0;
    panel.state = panel_open ? NSControlStateValueOn : NSControlStateValueOff;
}

// Starts a new list of takes. `viewing` is the older take that plays, or 0.
void retake_menu_takes(uint64_t current, uint64_t viewing) {
    @autoreleasepool {
        [takes removeAllItems];
        if (viewing != 0) {
            [takes addItem:entry([NSString stringWithFormat:@"Back to Take %llu", current], BACK, @"")];
            [takes addItem:entry([NSString stringWithFormat:@"Make Take %llu Current", viewing], MAKE, @"")];
            [takes addItem:[NSMenuItem separatorItem]];
        }
    }
}

// One take. A take without audio cannot play. `heard`: the take in the ears.
void retake_menu_take(uint64_t number, const uint8_t *label, uint64_t len, uint64_t ready, uint64_t heard) {
    @autoreleasepool {
        NSString *s = [[[NSString alloc] initWithBytes:label length:len encoding:NSUTF8StringEncoding] autorelease];
        NSMenuItem *i = entry(s ?: [NSString stringWithFormat:@"Take %llu", number], (NSInteger)(TAKE + number), @"");
        i.enabled = ready != 0;
        i.state = heard ? NSControlStateValueOn : NSControlStateValueOff;
        [takes addItem:i];
    }
}

#import <AVFoundation/AVFoundation.h>
#import <UniformTypeIdentifiers/UniformTypeIdentifiers.h>

// Decode once, in bounded chunks. Repeated placements read the same project WAV.
static BOOL writeProjectAudio(AVAudioFile *source, NSURL *url) {
    AVAudioFormat *format = source.processingFormat;
    NSDictionary *settings = @{ AVFormatIDKey: @(kAudioFormatLinearPCM),
        AVSampleRateKey: @(format.sampleRate), AVNumberOfChannelsKey: @(format.channelCount),
        AVLinearPCMBitDepthKey: @32, AVLinearPCMIsFloatKey: @YES,
        AVLinearPCMIsBigEndianKey: @NO, AVLinearPCMIsNonInterleaved: @NO };
    AVAudioFile *dest = [[AVAudioFile alloc] initForWriting:url settings:settings error:nil];
    if (!dest) return NO;
    AVAudioPCMBuffer *buf = [[AVAudioPCMBuffer alloc] initWithPCMFormat:format frameCapacity:16384];
    BOOL ok = buf != nil;
    while (ok && source.framePosition < source.length) {
        @autoreleasepool {
            ok = [source readIntoBuffer:buf error:nil] && buf.frameLength &&
                 [dest writeFromBuffer:buf error:nil];
        }
    }
#if !__has_feature(objc_arc)
    [buf release];
    [dest release];
#endif
    return ok;
}

// A second cut from the same recording shares its WAV. Never replace media
// that another clip or an earlier take still points at.
static NSString *importProjectAudio(NSString *project, NSURL *url, AVAudioFile *src) {
    NSFileManager *fm = NSFileManager.defaultManager;
    NSURL *dir = [[NSURL fileURLWithPath:project isDirectory:YES] URLByAppendingPathComponent:@"audio" isDirectory:YES];
    if (![fm createDirectoryAtURL:dir withIntermediateDirectories:YES attributes:nil error:nil]) return nil;
    NSURL *temp = [dir URLByAppendingPathComponent:[NSUUID.UUID.UUIDString stringByAppendingPathExtension:@"wav"]];
    if (!writeProjectAudio(src,temp)) { [fm removeItemAtURL:temp error:nil]; return nil; }
    NSString *base = url.lastPathComponent.stringByDeletingPathExtension;
    base = [[base componentsSeparatedByCharactersInSet:[NSCharacterSet characterSetWithCharactersInString:@":\\\n\r"]] componentsJoinedByString:@"-"];
    if (!base.length || [base lengthOfBytesUsingEncoding:NSUTF8StringEncoding] > 232) base = @"Clip";
    for (NSInteger i = 1; ; i++) {
        NSString *name = i == 1 ? [base stringByAppendingPathExtension:@"wav"] : [NSString stringWithFormat:@"%@ %ld.wav",base,(long)i];
        NSURL *dest = [dir URLByAppendingPathComponent:name];
        if (![fm fileExistsAtPath:dest.path]) {
            if (![fm moveItemAtURL:temp toURL:dest error:nil]) { [fm removeItemAtURL:temp error:nil]; return nil; }
        } else {
            if (![fm contentsEqualAtPath:temp.path andPath:dest.path]) continue;
            [fm removeItemAtURL:temp error:nil];
        }
        return [@"audio" stringByAppendingPathComponent:name];
    }
}

static int32_t audioForm(NSDictionary *input, NSURL *url, AVAudioFile *src, uint8_t *out, uint64_t cap) {
    if (!src || src.processingFormat.channelCount > 2 || src.length <= 0) return -1;
    double seconds = src.length / src.processingFormat.sampleRate;
    NSString *file = input[@"file"];
    BOOL edit = file.length > 0;
    NSAlert *alert = [[NSAlert alloc] init];
    alert.messageText = url.lastPathComponent;
    alert.informativeText = [NSString stringWithFormat:@"%.3f s  •  %@ beats per bar.\nSet a length in beats to stretch independently of pitch. Use 0 for tape speed.\n%@", seconds, input[@"beats_per_bar"],
        edit ? @"Changes apply to every repeat of this pattern." : @"The song keeps a local WAV copy."];
    NSArray *labels = @[@"Source start (s)", @"Source end (s)", @"Pitch (semitones)", @"Stretch to (beats)", @"Start bar"];
    NSArray *values = @[input[@"start"], edit ? input[@"end"] : @(seconds), input[@"pitch"], input[@"beats"], input[@"bar"]];
    int rows = edit ? 4 : 5;
    NSView *view = [[NSView alloc] initWithFrame:NSMakeRect(0,0,290,rows*32)];
    NSTextField *fields[5];
    for (int i=0; i<rows; i++) {
        int y = (rows-1-i)*32;
        NSTextField *label = [NSTextField labelWithString:labels[i]];
        label.frame = NSMakeRect(0,y+3,145,22);
        [view addSubview:label];
        fields[i] = [[NSTextField alloc] initWithFrame:NSMakeRect(146,y,144,25)];
        fields[i].stringValue = [values[i] stringValue];
        [view addSubview:fields[i]];
        if (i) fields[i-1].nextKeyView = fields[i];
#if !__has_feature(objc_arc)
        [fields[i] release];
#endif
    }
    alert.accessoryView = view;
    [alert addButtonWithTitle:edit ? @"Apply" : @"Add Clip"];
    [alert addButtonWithTitle:@"Cancel"];
    alert.window.initialFirstResponder = fields[0];
#if !__has_feature(objc_arc)
    [view release];
    [alert autorelease];
#endif
    double v[5] = {0,0,0,0,1};
    for (;;) {
        if ([alert runModal] != NSAlertFirstButtonReturn) return 0;
        BOOL ok = YES;
        for (int i=0; i<rows; i++) {
            NSScanner *scan = [NSScanner scannerWithString:[fields[i].stringValue stringByReplacingOccurrencesOfString:@"," withString:@"."]];
            if (![scan scanDouble:&v[i]] || !scan.isAtEnd || !isfinite(v[i])) ok = NO;
        }
        if (ok && v[0]>=0 && v[1]<=seconds+1e-9 &&
            round(v[1]*src.processingFormat.sampleRate)>round(v[0]*src.processingFormat.sampleRate) &&
            v[3]>=0 && fabs(v[2])<=48 && floor(v[2])==v[2] && v[4]>=1 && floor(v[4])==v[4] && v[4]<=[input[@"bars"] doubleValue]) {
            double room = edit ? [input[@"room"] doubleValue] : ([input[@"bars"] doubleValue] - v[4] + 1) * [input[@"beats_per_bar"] doubleValue];
            if (v[3] > room) {
                alert.informativeText = [NSString stringWithFormat:@"There are %g beats left in this %@. Choose a shorter length or use 0 for tape speed.", room, edit ? @"pattern" : @"song"];
                continue;
            }
            double bars = v[3] > 0 ? ceil(v[3] / [input[@"beats_per_bar"] doubleValue]) : ceil((v[1]-v[0]) / exp2(v[2]/12.0) / [input[@"bar_seconds"] doubleValue]);
            for (NSArray *span in input[@"occupied"]) {
                if (v[4] < [span[1] doubleValue] && v[4]+bars > [span[0] doubleValue]) ok = NO;
            }
            if (ok) break;
            alert.informativeText = @"A clip already occupies those bars. Choose an empty range.";
            continue;
        }
        alert.informativeText = [NSString stringWithFormat:@"Choose a range within %.8f seconds, whole semitones from −48 to 48, a beat length within the song and a bar from 1 to %@.",seconds,input[@"bars"]];
    }
    if (!edit) {
        file = importProjectAudio(input[@"dir"], url, src);
        if (!file) return -1;
    }
    NSData *data = [NSJSONSerialization dataWithJSONObject:@{@"file":file, @"start":@(v[0]), @"end":@(v[1]), @"pitch":@((int)v[2]), @"bar":@((int)v[4]), @"beats":@(v[3])} options:0 error:nil];
    if (!data.length || data.length > cap) return -1;
    [data getBytes:out length:data.length];
    return (int32_t)data.length;
}

int32_t retake_menu_audio_clip(const uint8_t *bytes, uint64_t len, uint8_t *out, uint64_t cap) {
    @autoreleasepool {
        NSDictionary *input = [NSJSONSerialization JSONObjectWithData:[NSData dataWithBytes:bytes length:len] options:0 error:nil];
        NSURL *url;
        if ([input[@"file"] length]) {
            url = [[NSURL fileURLWithPath:input[@"dir"] isDirectory:YES] URLByAppendingPathComponent:input[@"file"]];
        } else {
            NSOpenPanel *panel = [NSOpenPanel openPanel];
            panel.title = @"Choose an audio clip";
            panel.prompt = @"Choose Audio";
            if (@available(macOS 11.0, *)) panel.allowedContentTypes = @[UTTypeAudio];
            if ([panel runModal] != NSModalResponseOK) return 0;
            url = panel.URL;
        }
        AVAudioFile *source = [[AVAudioFile alloc] initForReading:url error:nil];
        int32_t result = audioForm(input,url,source,out,cap);
#if !__has_feature(objc_arc)
        [source release];
#endif
        return result;
    }
}
