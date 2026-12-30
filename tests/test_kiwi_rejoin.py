"""Run the patched KIWI scan selection code against synthetic channel lists."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
rel = Path('qca-wifi-host-cmn/umac/scan/core/src/wlan_scan_manager.c')
with TemporaryDirectory() as d:
    src = Path(d)/rel
    src.parent.mkdir(parents=True)
    ezjb = sys.argv[1:] == ['--ezjb']
    donor = 's24-ezjb' if ezjb else 's24-sparse'
    src.write_bytes((root/'source'/donor/'vendor/qcom/opensource/wlan'/rel).read_bytes())
    patch = (root/'patches'/('kiwi-ezjb.patch' if ezjb else 'kiwi-rejoin.patch')).read_text()
    hunk = next(block for block in patch.split('--- a/') if block.startswith(str(rel)+'\n'))
    subprocess.run(['patch','--batch','--forward','-F0','-s','-p1','-d',d], check=True,
                   input=('--- a/'+hunk).encode())
    assert src.read_bytes() == (root/'out'/('ezjb' if ezjb else 'wlan')/rel).read_bytes()
    text = src.read_text()
    assert text.index('scm_update_channel_list(req, scan_obj);') < text.index('kiwi_rejoin_scan(req);')
    helper = text[text.index('static void kiwi_rejoin_scan('):].split('\n}',1)[0]+'\n}'
    fixture = r'''
#include <assert.h>
#include <stdbool.h>
#define READ_ONCE(x) (x)
#define WLAN_REG_IS_5GHZ_CH_FREQ(f) ((f)>=5000 && (f)<5900)
#define SCAN_TYPE_DEFAULT 0
#define QDF_STA_MODE 1
#define SCAN_DWELL_MODE_STATIC 0
#define SCAN_FLAG_EXT_FILTER_PUBLIC_ACTION_FRAME 8
#define wlan_vdev_mlme_get_opmode(v) (v)
#define wlan_vdev_get_psoc(v) (v)
#define policy_mgr_get_connection_count(v) connected
#define scm_info(...) ((void)0)
#define cmpxchg(p,a,b) __sync_val_compare_and_swap(p,a,b)
static unsigned int kiwi_rejoin_mhz, connected;
struct chan_list {unsigned num_chan; struct {unsigned freq;} chan[3];};
struct scan_req_params {
    struct chan_list chan_list;
    unsigned scan_type, scan_f_passive, scan_f_bcast_probe, scan_ctrl_flags_ext;
    unsigned adaptive_dwell_time_mode, dwell_time_passive;
};
struct scan_start_request {int vdev; struct scan_req_params scan_req;};
''' + helper + r'''
int main(void) {
    struct scan_start_request normal={1,{{3,{{2412},{5180},{5220}}},0,0,1,4,1,70}};
    for (int i=0; i<7; i++) {
        struct scan_start_request req=normal;
        kiwi_rejoin_mhz=5180;
        connected=i==1;
        if(i==0) req.vdev=2;
        if(i==2) req.scan_req.scan_type=3;
        if(i==3) kiwi_rejoin_mhz=2412;
        if(i==4) kiwi_rejoin_mhz=5240;
        if(i==5) kiwi_rejoin_mhz=0;
        if(i==6) req.scan_req.chan_list.num_chan=0;
        unsigned f=kiwi_rejoin_mhz, n=req.scan_req.chan_list.num_chan;
        kiwi_rejoin_scan(&req);
        assert(kiwi_rejoin_mhz==f && req.scan_req.chan_list.num_chan==n);
        assert(!req.scan_req.scan_f_passive && req.scan_req.scan_f_bcast_probe);
    }
    struct scan_start_request req=normal;
    kiwi_rejoin_scan(&req);
    assert(kiwi_rejoin_mhz==0 && req.scan_req.chan_list.num_chan==1);
    assert(req.scan_req.chan_list.chan[0].freq==5180);
    assert(req.scan_req.scan_f_passive && !req.scan_req.scan_f_bcast_probe);
    assert(req.scan_req.dwell_time_passive==160 && req.scan_req.scan_ctrl_flags_ext==12);
    kiwi_rejoin_scan(&normal);
    assert(normal.scan_req.chan_list.num_chan==3 && !normal.scan_req.scan_f_passive);
}
'''
    exe = Path(d)/'test'
    subprocess.run(['clang','-std=c11','-Wall','-Werror','-x','c','-','-o',exe],
                   input=fixture,text=True,check=True)
    subprocess.run([exe],check=True)
    print('PASS one-shot disconnected 5 GHz scan, filtered channels and subsequent full scans')
