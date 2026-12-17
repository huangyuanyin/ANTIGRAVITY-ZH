// User login helper. Observe only new launches of the installed Google app.
#import <AppKit/AppKit.h>
#import <sys/sysctl.h>
static NSString *const path = @"/Applications/Antigravity.app";
static NSTask *session;
static NSString *testHome;
static NSString *script;
static double lastAttempt = -100;

static void logStatus(NSString *status) {
    fprintf(stderr,"%s %s\n",NSDate.date.description.UTF8String,status.UTF8String);
    fflush(stderr);
}
// Skip launches with files, URLs, other profiles or debugging options.
// Read only argv for this one new process. Never log argv or environment.
static BOOL isPlainLaunch(pid_t pid) {
    int mib[]={CTL_KERN,KERN_PROCARGS2,pid};
    size_t size=0;
    if(sysctl(mib,3,NULL,&size,NULL,0)!=0 || size<8) return NO;
    NSMutableData *data=[NSMutableData dataWithLength:size];
    if(sysctl(mib,3,data.mutableBytes,&size,NULL,0)!=0) return NO;
    const char *p=data.bytes,*end=p+size;
    int count; memcpy(&count,p,sizeof count); p+=sizeof count;
    if(count<1 || count>16) return NO;
    while(p<end && *p) ++p;
    while(p<end && !*p) ++p;
    BOOL profile=NO;
    for(int i=0;i<count;i++){
        if(p>=end) return NO;
        size_t n=strnlen(p,end-p);
        if(n>=end-p) return NO;
        NSString *arg=[[NSString alloc] initWithBytes:p length:n encoding:NSUTF8StringEncoding];
        p+=n+1;
        if(!arg) return NO;
        if(i==0 || [arg hasPrefix:@"-psn_"] || [arg isEqual:@"-NSDocumentRevisionsDebugMode"] ||
           [arg isEqual:@"YES"] || [arg isEqual:@"NO"]) continue;
        if(testHome && [arg isEqual:[NSString stringWithFormat:@"--user-data-dir=%@/profile",testHome]]) {
            profile=YES; continue;
        }
        return NO;
    }
    return testHome ? profile : !profile;
}

static void handle(NSRunningApplication *a) {
    if(![a.bundleIdentifier isEqual:@"com.google.antigravity"] || ![a.bundleURL.path isEqual:path] ||
       ![a.executableURL.path isEqual:[path stringByAppendingString:@"/Contents/MacOS/Antigravity"]] ||
       a.terminated || session.running || !isPlainLaunch(a.processIdentifier)) return;
    double now=NSProcessInfo.processInfo.systemUptime;
    if(now-lastAttempt < 3) { logStatus(@"Skipped rapid repeat"); return; }
    lastAttempt=now;
    logStatus(@"Checking fresh launch");
    NSPipe *reply=[NSPipe pipe], *control=[NSPipe pipe];
    NSTask *task=[NSTask new];
    task.executableURL=[NSURL fileURLWithPath:@"/usr/bin/python3"];
    task.arguments=@[@"-I",@"-B",script,@"--watch-session",testHome ?: @""];
    task.standardInput=control; task.standardOutput=reply;
    task.standardError=NSFileHandle.fileHandleWithStandardError;
    session=task;
    if(![task launchAndReturnError:nil]) { logStatus(@"Could not start language helper");return; }
    // Never close the original unless the matching signed resources are ready.
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0), ^{
        NSData *bytes=reply.fileHandleForReading.availableData;
        NSString *line=[[NSString alloc] initWithData:bytes encoding:NSUTF8StringEncoding];
        if(![line isEqual:@"READY\n"]){
            logStatus(@"Preflight failed. Leaving the original open.");
            [control.fileHandleForWriting closeFile];
            return;
        }
        dispatch_async(dispatch_get_main_queue(), ^{
            if(a.terminated || !task.running || NSProcessInfo.processInfo.systemUptime-now>3 ||
               !isPlainLaunch(a.processIdentifier) || ![a terminate]){
                logStatus(@"Skipped late or cancelled launch");
                [control.fileHandleForWriting closeFile]; return;
            }
            dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0), ^{
                for(int i=0;i<120 && !a.terminated;i++) [NSThread sleepForTimeInterval:.05];
                if(a.terminated && task.running) {
                    logStatus(@"Original exited normally; starting Chinese session");
                    [control.fileHandleForWriting writeData:[@"GO\n" dataUsingEncoding:NSUTF8StringEncoding] error:nil];
                } else logStatus(@"Quit not confirmed. No relaunch.");
                [control.fileHandleForWriting closeFile];
                while(true) {
                    NSData *result=reply.fileHandleForReading.availableData;
                    if(!result.length) break;
                    NSString *msg=[[NSString alloc] initWithData:result encoding:NSUTF8StringEncoding];
                    if([msg hasPrefix:@"OK "]) logStatus(@"zh-CN loaded");
                    else if([msg hasPrefix:@"TEST "]) logStatus(msg);
                    else logStatus(@"Session ended before Chinese loaded");
                }
            });
        });
    });
}

int main(int argc,char **argv) {
    @autoreleasepool {
        if(argc!=2 && argc!=3) return 2;
        script=[NSString stringWithUTF8String:argv[1]];
        if(argc==3) testHome=[NSString stringWithUTF8String:argv[2]];
        [[[NSWorkspace sharedWorkspace] notificationCenter]
            addObserverForName:NSWorkspaceDidLaunchApplicationNotification object:nil
            queue:NSOperationQueue.mainQueue usingBlock:^(NSNotification *note) {
                handle(note.userInfo[NSWorkspaceApplicationKey]);
            }];
        logStatus(@"Ready");
        while(1) { @autoreleasepool { [NSRunLoop.currentRunLoop runUntilDate:[NSDate dateWithTimeIntervalSinceNow:.2]]; } }
    }
    return 0;
}
