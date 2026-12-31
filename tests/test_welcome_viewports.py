#!/usr/bin/env python3
"""Native Welcome flow: scroll original actions, keep caption ink inside cards.

Runs the real installed QML host with private buses/config/cache. It does not
install apps, change a theme, or activate the live installer destination.
"""
from pathlib import Path
import datetime as dt
import json
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT/'system_files/usr/share/moos/apps/welcome/main.qml'
DRIVER = r'''
    Gate.TestCase {
        id: viewportCheck
        name: "MoOSWelcomeViewports"
        when: true
        function test_originalActionsAndPages() {
            wait(900);
            if (win.height+win.fs(56)>Screen.desktopAvailableHeight+1)
                console.warn("MOOS_WELCOME_VIEWPORTS_FAILED initial window leaves no native frame room");
            verify(win.height+win.fs(56)<=Screen.desktopAvailableHeight+1,"initial window leaves no native frame room");
            win.minimumWidth=0; win.minimumHeight=0;
            win.width=__WIDTH__; win.height=__HEIGHT__; win.lang="__LANG__";
            wait(180);
            function fits(item, owner) {
                const p=item.mapToItem(owner,0,0);
                return p.x>=-1 && p.y>=-1 && p.x+item.width<=owner.width+1 && p.y+item.height<=owner.height+1;
            }
            function ink(item, owner) {
                if (!item.visible) return;
                if (item.text !== undefined && String(item.text).length && item.paintedWidth !== undefined) {
                    if (item.paintedWidth>item.width+1 || item.paintedHeight>item.height+1)
                        console.warn("MOOS_WELCOME_VIEWPORTS_FAILED caption ink clipped: "+item.text);
                    verify(item.paintedWidth<=item.width+1 && item.paintedHeight<=item.height+1,
                           "caption ink clipped: "+item.text);
                    verify(fits(item,owner),"caption outside card: "+item.text);
                }
                for (let child of item.children || []) ink(child,owner);
            }
            function reveal(item,page) {
                item.forceActiveFocus(Qt.TabFocusReason); wait(180);
                verify(fits(item,page),"focused original action outside viewport");
                ink(item,item);
            }
            // Preserve both live actions. Natural wheel scrolling must recover
            // them before pointer and keyboard use of the original Begin.
            mouseWheel(hero,hero.width/2,hero.height/2,0,-3000); wait(500);
            tryCompare(hero,"moving",false,3000);
            compare(win.live,__LIVE__,"launcher mode");
            compare(liveInstallButton.visible,win.live,"installer belongs only to live media");
            if (!fits(welcomeHeroBegin,hero))
                console.warn("MOOS_WELCOME_VIEWPORTS_FAILED live actions did not scroll into view");
            verify(fits(welcomeHeroBegin,hero),"begin button in view");
            ink(welcomeHeroBegin,welcomeHeroBegin);
            if (win.live) {
                if (!fits(liveInstallButton,hero))
                    console.warn("MOOS_WELCOME_VIEWPORTS_FAILED live actions did not scroll into view");
                verify(fits(liveInstallButton,hero),"live actions did not scroll into view");
                ink(liveInstallButton,liveInstallButton);
            } else {
                verify(!liveInstallButton.activeFocusOnTab,"hidden installer is not a keyboard target");
            }
            mouseClick(welcomeHeroBegin,welcomeHeroBegin.width/2,welcomeHeroBegin.height/2); wait(100);
            compare(win.step,1,"original Begin pointer destination");
            win.goBack(); wait(100);
            reveal(welcomeHeroBegin,hero); keyClick(Qt.Key_Return); wait(100);
            compare(win.step,1,"original Begin keyboard destination");
            for (let grid of [lookGrid,directionGrid]) {
                win.step=grid===lookGrid?1:2; wait(180);
                const page=grid===lookGrid?lookPage:dirPage;
                for (let card of grid.children) {
                    if (!card.activeFocusOnTab) continue;
                    reveal(card,page); ink(card,card);
                }
            }
            // No store process or account data. Exercise the original reader
            // against successive real files in this private cache.
            const id = "org.secuso.privacyfriendlysudoku";
            win.step=3;
            win.picks=({});
            win.startInstall();
            verify(win.step===4 && win.installFinished && !win.installing && !win.installHadFailures,
                   "empty selection completes without a Store operation");
            win.installFinished=false;
            win.queue=[id,"firefox"];
            win.waitingForJob=true;
            win.installing=true;
            function poll(name) {
                win.jobPath=win.cacheDir+"/"+name+".json";
                pollTimer.triggered();
            }
            poll("running");
            verify(!win.waitingForJob && win.installing,"first matching transaction");
            wait(200);
            function checkQueue() {
                let rows=0;
                for (let row of installCol.children) {
                    if (row.visible && row.modelData !== undefined) {
                        ++rows;
                        verify(row.width<=installFlick.width+1,"install row fits the viewport");
                        ink(row,row);
                    }
                }
                compare(rows,2,"both original applications rendered");
            }
            checkQueue();
            for (let name of ["different","other-action","duplicate","incomplete","malformed","unknown","bad-progress","bad-item"]) {
                poll(name);
                verify(win.installing && !win.installFinished, "refuse unrelated result "+name);
                compare(win.installJob.job_id,"a".repeat(32),"keep original job");
            }
            poll("running");
            compare(win.jobWaitTicks,0,"fresh report clears misses");
            poll("success");
            verify(win.installFinished && !win.installHadFailures,"success for original request");
            compare(win.installState[id].state,"done","localized already-installed result");
            win.installing=true; win.installFinished=false; win.waitingForJob=true;
            poll("partial");
            verify(win.installFinished && win.installHadFailures,"partial is not success");
            compare(win.installState[id].state,"fail","individual failure");
            win.installing=true; win.installFinished=false; win.waitingForJob=true;
            poll("stale");
            verify(win.trackingLost && !win.installing,"expired active job");
            win.installing=true; win.installFinished=false; win.waitingForJob=true; win.trackingLost=false;
            poll("running");
            for (let n=0;n<40;++n) poll("absent");
            verify(win.installing, "temporary absence still recoverable");
            poll("absent");
            wait(180);
            verify(win.trackingLost && win.installFinished && !win.installing,"missing report is bounded");
            compare(win.installState[id].state,"unknown","missing is not a failed installation");
            compare(win.installState.firefox.state,"done","confirmed result kept");
            checkQueue();
            verify(fits(installContinue,installPage),"can leave after losing progress");
            installContinue.forceActiveFocus(Qt.TabFocusReason);
            verify(installFlick.height>0, "queue remains visible");
            if (installFlick.contentHeight>installFlick.height+1) {
                keyClick(Qt.Key_PageDown); wait(80);
                verify(installFlick.contentY>0, "keyboard can inspect the rest of the queue");
                keyClick(Qt.Key_PageUp); wait(80);
                compare(installFlick.contentY,0,"can return to heading");
            }
            keyClick(Qt.Key_Return); wait(180);
            compare(win.step,5,"continue after lost job");
            for (let action of [welcomeOpenStore,welcomeOpenMira,welcomeConnectDevices]) reveal(action,donePage);
            // Exercise the existing device popup, without launching Settings
            // or any privileged/hardware action from inside it.
            keyClick(Qt.Key_Return); wait(150); verify(devicesPopup.opened,"device popup destination");
            devicesPopup.close(); wait(80);
            console.warn("MOOS_WELCOME_VIEWPORTS_PASS "+JSON.stringify({width:win.width,height:win.height,fontScale:win.fontScale,rtl:win.rtl}));
        }
    }
'''


class WelcomeViewports(unittest.TestCase):
    @unittest.skipUnless(shutil.which('moos-qml-shell'), 'native MoOS QML host unavailable on SDK-free worker')
    def test_native_actions_cards_and_broken_scroll(self):
        with tempfile.TemporaryDirectory(prefix='moos-welcome-viewports-') as td:
            private = Path(td)
            for name in ('home','runtime','config','cache','data'):
                (private/name).mkdir(mode=0o700)
            env = dict(os.environ, HOME=str(private/'home'), XDG_RUNTIME_DIR=str(private/'runtime'),
                XDG_CONFIG_HOME=str(private/'config'), XDG_CONFIG_DIRS=str(private/'config'),
                XDG_CACHE_HOME=str(private/'cache'), XDG_DATA_HOME=str(private/'data'),
                XDG_DATA_DIRS=str(ROOT/'system_files/usr/share')+':/usr/share',
                DBUS_SESSION_BUS_ADDRESS='unix:path='+str(private/'absent-session'),
                DBUS_SYSTEM_BUS_ADDRESS='unix:path='+str(private/'absent-system'),
                QT_QPA_PLATFORM='offscreen', QT_QUICK_BACKEND='software',
                QML_IMPORT_PATH=str(ROOT/'system_files/usr/lib64/qt6/qml'),
                QML_DISABLE_DISK_CACHE='1', QML_XHR_ALLOW_FILE_READ='1',
                QT_QPA_PLATFORMTHEME='kde', QT_QUICK_CONTROLS_STYLE='Basic',
                QT_FORCE_STDERR_LOGGING='1', LANG='en_US.UTF-8')
            from native_meyar_fontconfig import configure
            configure(env,private)
            store=private/'cache/store'
            store.mkdir()
            now=dt.datetime.now(dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
            app="org.secuso.privacyfriendlysudoku"
            done=dict(id="firefox",state="done",progress=100)
            running=dict(id=app,state="running",progress=20)
            skipped=dict(id=app,state="skipped",progress=100,message_key="already_installed_user",message="مثبت")
            job=dict(schema=1,job_id="a"*32,action="install",state="success",started_at=now,
                     updated_at=now,items=[done,skipped])
            for name, changes in {
                "success":{}, "running":dict(state="running",items=[running,done]),
                "different":dict(job_id="b"*32), "other-action":dict(action="update"),
                "duplicate":dict(items=[done,done]), "incomplete":dict(items=[done,running]),
                "unknown":dict(state="other"), "malformed":dict(items=[None,done]),
                "bad-progress":dict(progress=-1), "bad-item":dict(items=[done,dict(skipped,progress=101)]),
                "partial":dict(state="partial",items=[done,dict(id=app,state="failed")]),
                "stale":dict(state="running",items=[done,running],updated_at="2020-01-01T00:00:00Z")
            }.items():
                (store/(name+'.json')).write_text(json.dumps(dict(job,**changes)))
            for width,height,language,font,live,broken in [
                    (640,480,'ar',10,True,None), (360,640,'ar',16,True,None),
                    (331,550,'ar',16,True,None), (1536,864,'en',10,True,None),
                    (331,550,'en',16,False,None), (960,1600,'ar',10,False,None),
                    (640,480,'ar',10,True,'scroll'), (360,640,'ar',16,True,'frame'),
                    (331,550,'ar',16,True,'word')]:
                colors=(ROOT/'system_files/usr/share/color-schemes/MoOSUI2Aurora.colors').read_text()
                (private/'config/kdeglobals').write_text(colors+'\n[General]\nfont=Meyar Sans,'+str(font)+
                    '\n[KDE]\nAnimationDurationFactor=0\nLookAndFeelPackage=org.moos.ui2.aurora\n[Icons]\nTheme=MoOSUI2Aurora\n')
                (private/'config/plasmarc').write_text('[Theme]\nname=MoOSUI2Aurora\n')
                body=SOURCE.read_text().replace('import QtQuick\n','import QtQuick\nimport QtTest as Gate\n',1)
                body=body.replace("readonly property string jobPath:", "property string jobPath:")
                if broken == 'scroll':
                    needle='id: hero\n                columnItem: heroColumn'
                    self.assertEqual(body.count(needle),1)
                    body=body.replace(needle,needle+'\n                interactive: false',1)
                if broken == 'frame':
                    needle='height: Math.min(760, availableWindowHeight)'
                    self.assertEqual(body.count(needle),1)
                    body=body.replace(needle,'height: Math.min(760, Screen.desktopAvailableHeight * 0.92)',1)
                if broken == 'word':
                    needle='font.pixelSize: win.typePx(13)\n                                            wrapMode: Text.Wrap\n                                            maximumLineCount: 2'
                    self.assertEqual(body.count(needle),1)
                    body=body.replace(needle,needle.replace('Text.Wrap','Text.WordWrap'),1)
                driver=DRIVER.replace('__WIDTH__',str(width)).replace('__HEIGHT__',str(height)).replace('__LANG__',language)
                driver=driver.replace('__LIVE__',json.dumps(live))
                body=body[:body.rfind('}')]+driver+body[body.rfind('}'):]
                qml=private/'welcome.qml'; qml.write_text(body)
                result=subprocess.run(['/usr/bin/moos-qml-shell','--app-id','org.moos.welcome',
                    '--icon','moos-welcome','--qml',str(qml),'--','--cache='+str(private/'cache/store'),
                    '--live='+str(int(live)),'--device-plan='+str(private/'absent-plan.json')],
                    env=env,capture_output=True,text=True,timeout=25)
                log=result.stdout+result.stderr
                if broken:
                    self.assertNotIn('MOOS_WELCOME_VIEWPORTS_PASS ',log)
                    self.assertIn('live actions did not scroll into view' if broken=='scroll' else
                        'initial window leaves no native frame room' if broken=='frame' else
                        'caption ink clipped:',log,log[-8000:])
                else:
                    self.assertEqual(result.returncode,0,log[-8000:])
                    self.assertIn('MOOS_WELCOME_VIEWPORTS_PASS ',log,log[-8000:])
                    for error in ('ReferenceError:','TypeError:','Cannot assign','is not a type','Binding loop','Detected recursive rearrange'):
                        self.assertNotIn(error,log,log[-8000:])


if __name__ == '__main__':
    unittest.main()
