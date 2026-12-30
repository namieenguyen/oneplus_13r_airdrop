"""Reapply the port to pristine donor files and exercise the actual mode and fault code."""
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
donor = root / 'source/s24-sparse/vendor/qcom/opensource/wlan'
staged = root / 'out/wlan'
patches = [(root / 'patches' / f'kiwi-{name}.patch').read_text()
           for name in ['wondertap', 'wondertap-he', 'rejoin', 'wonder-recovery']]
ezjb = sys.argv[1:] == ['--ezjb']
if ezjb:
    donor = root / 'source/s24-ezjb/vendor/qcom/opensource/wlan'
    staged = root / 'out/ezjb'
    patches = [(root / 'patches/kiwi-ezjb.patch').read_text()]
paths = set(re.findall(r'^--- a/(\S+)', '\n'.join(patches), re.M))
with TemporaryDirectory() as directory:
    temp = Path(directory)
    for name in paths:
        (temp / name).parent.mkdir(parents=True, exist_ok=True)
        (temp / name).write_bytes((donor / name).read_bytes())
    for patch in patches:
        subprocess.run(['patch', '--batch', '-s', '-p1', '-F0'], input=patch, text=True,
                       cwd=temp, check=True)
    for name in paths:
        assert (temp / name).read_bytes() == (staged / name).read_bytes(), name
    print('PASS exact reproduction of patched sources from the donor')
    cmn = temp / 'qca-wifi-host-cmn'
    hdd = temp / 'qcacld-3.0/core/hdd/src'
    wonder = (hdd / 'wlan_hdd_wondertap.c').read_text()
    vdev = (cmn / 'umac/mlme/vdev_mgr/core/src/vdev_mgr_ops.c').read_text()
    tlv = (donor / 'qca-wifi-host-cmn/wmi/src/wmi_unified_tlv.c').read_text()
    api = (donor / 'fw-api/fw/wmi_unified.h').read_text()
    modes = (donor / 'qca-wifi-host-cmn/wmi/inc/wmi_unified_param.h').read_text()
    assert re.search(r'case PLD_FW_DOWN:\s+wlan_hdd_wondertap_fault\(\);',
                     (hdd / 'wlan_hdd_driver_ops.c').read_text())
    shutdown = (hdd / 'wlan_hdd_power.c').read_text().split('QDF_STATUS hdd_wlan_shutdown(void)')[1]
    assert shutdown.index('wlan_hdd_wondertap_fault();') < shutdown.index('wlan_hdd_wondertap_unregister_ops(')
    assert re.search(r'wlan_hdd_wondertap_fault\(\);\s+hdd_err\("wondertap vdev up failed', wonder)
    assert vdev.index('param->channel.phy_mode = mlme_obj->mgmt.generic.phy_mode;') < vdev.index('kiwi_wonder_start_mode(mlme_obj, des_chan, param, op_mode);')
    def function(text, signature):
        return text[text.index(signature):].split('\n}', 1)[0] + '\n}\n'
    guards = checks = after_fault = ''
    if ezjb:
        driver = (hdd / 'wlan_hdd_driver_ops.c').read_text()
        radio = (root / 'inputs/firmware/s24-kiwi-c3-01013/amss20.bin').read_bytes()
        build = re.search(rb'QC_IMAGE_VERSION_STRING=(WLAN\.HMT\.[-\w.]+)', radio)[1].decode()
        init = function(wonder, 'int wlan_hdd_wondertap_init(')
        assert init.index('hdd_trigger_psoc_idle_restart(') < init.index('kiwi_wonder_firmware_ok(') < init.index('__wlan_hdd_create_wondertap_intf(')
        assert 'hdd_reg_set_country(' not in wonder
        tap = (temp / 'wonder/wondertap.c').read_text()
        assert function(tap, 'int wondertap_init(').count('wondertap_ops->init(') == 1
        assert 'WONDER_INIT_RETRY' not in tap
        guards = '#define IMAGE_ID "' + build + '"\n' + r'''
#include <string.h>
struct pld_soc_info { char fw_build_id[129]; };
static const char *fw;
static int pld_get_soc_info(struct device *d, struct pld_soc_info *i) {
    if (!fw) return -ENODEV;
    strcpy(i->fw_build_id,fw);
    return 0;
}
enum pld_bus_type { PCIE };
struct osif_psoc_sync {int held;};
static struct osif_psoc_sync sync_obj;
static int osif_psoc_sync_op_start(struct device *d,struct osif_psoc_sync **s) {
    *s=&sync_obj; sync_obj.held++; return 0;
}
static void osif_psoc_sync_op_stop(struct osif_psoc_sync *s) { s->held--; }
static int calls;
static int wlan_hdd_runtime_suspend(struct device *d) { calls++; return 0; }
''' + function(wonder, 'static bool kiwi_wonder_firmware_ok(') + function(
            wonder, 'bool wlan_hdd_wondertap_faulted(') + function(
            driver, 'static int wlan_hdd_pld_runtime_suspend(')
        checks = '''
    const char *bad[] = {NULL, "", "WLAN.HMT.2.0-01788", "WLAN.HMT.2.0.c3-01013",
                         IMAGE_ID ".1", "unknown-" IMAGE_ID};
    for (unsigned i=0; i<sizeof(bad)/sizeof(*bad); i++) {
        fw = bad[i];
        assert(wlan_hdd_wondertap_register_ops(&d)==-EOPNOTSUPP && d.registered==0);
    }
    fw = "QC_IMAGE_VERSION_STRING=" IMAGE_ID;
    assert(kiwi_wonder_firmware_ok(&d));
    fw = IMAGE_ID;
    assert(wlan_hdd_pld_runtime_suspend(&d,PCIE)==0 && calls==1 && !sync_obj.held);
'''
        after_fault = '''
    assert(wlan_hdd_pld_runtime_suspend(&d,PCIE)==-EBUSY && calls==1 && !sync_obj.held);
'''
    wmi = api[api.index('#define WMI_SET_CHANNEL_MODE('):].split('\n\n', 1)[0]
    copy = re.search(r'WMI_SET_CHANNEL_MODE\(chan, req->channel.phy_mode\);', tlv)[0]
    mode_values = '\n'.join('#define '+name+' '+re.search(name+r'\s*=\s*(\d+)',modes)[1]
                            for name in ['WMI_HOST_MODE_11BE_EHT20_2G','WMI_HOST_MODE_11AX_HE20_2G'])
    translated = wonder.split('Cap the translated mode')[1].split('*/',1)[1].split('hdd_debug',1)[0]
    code = r'''
#include <assert.h>
#include <stdint.h>
#include <errno.h>
#include <stdbool.h>
#define READ_ONCE(x) (x)
#define WRITE_ONCE(x,y) ((x)=(y))
#define hdd_err(...) ((void)0)
#define WLAN_REG_IS_24GHZ_CH_FREQ(f) ((f)>=2412 && (f)<=2484)
enum QDF_OPMODE { QDF_STA_MODE, QDF_MONITOR_MODE, QDF_PASSTHRU_MODE };
enum wlan_phymode { WLAN_PHYMODE_11AXG_HE20=22, WLAN_PHYMODE_11BEG_EHT20=32 };
enum { MLME_DOT11_MODE_11AX, MLME_DOT11_MODE_11BE, MLME_DOT11_MODE_11BE_ONLY, LEGACY };
enum { CH_WIDTH_20MHZ, CH_WIDTH_40MHZ };
struct wlan_channel {int ch_width, ch_phymode, puncture_bitmap;};
struct vdev_start_params {struct {int mhz,phy_mode,puncture_bitmap;} channel; int eht_ops;};
struct vdev_mlme_obj {struct {struct {int phy_mode;} generic;} mgmt;};
static bool kiwi_wonder_fault;
struct device {int registered;};
static int wlan_drv_wondertap_priv;
static int pld_set_vendor_wonder_priv_data(struct device *d, int *priv) {
    assert(priv == &wlan_drv_wondertap_priv);
    return d->registered++;
}
''' + mode_values + '\n' + wmi + '\n' + function(vdev, 'static void kiwi_wonder_start_mode(') + function(
        wonder, 'void wlan_hdd_wondertap_fault(') + guards + function(wonder, 'int wlan_hdd_wondertap_register_ops(') + '''
static int translate(int freq, int ch_width, int mode) {
    struct {int freq;} args = {freq}, *params = &args;
    struct {int dot11mode;} req = {mode};
''' + translated + '''
    return req.dot11mode;
}
static void check(enum QDF_OPMODE op, int freq, int width, int mode, bool cap) {
    struct vdev_mlme_obj obj = {{{mode}}};
    struct wlan_channel ch = {width,32,5};
    struct vdev_start_params p = {{freq,mode,5},7}, *req = &p;
    struct {unsigned info;} wire = {0x100}, *chan = &wire;
    kiwi_wonder_start_mode(&obj, &ch, req, op);
''' + copy + '''
    assert(wire.info == (0x100u | (cap ? 21u : (unsigned)mode)));
    assert(obj.mgmt.generic.phy_mode == (cap ? 21 : mode));
    assert(ch.ch_phymode == (cap ? 22 : 32));
    assert(ch.puncture_bitmap == (cap ? 0 : 5));
    assert(p.channel.puncture_bitmap == (cap ? 0 : 5));
    assert(p.eht_ops == (cap ? 0 : 7));
}
int main(void) {
    assert(translate(2437,0,MLME_DOT11_MODE_11BE)==MLME_DOT11_MODE_11AX);
    assert(translate(2437,0,MLME_DOT11_MODE_11BE_ONLY)==MLME_DOT11_MODE_11AX);
    assert(translate(2484,0,LEGACY)==LEGACY);
    assert(translate(5180,0,MLME_DOT11_MODE_11BE)==MLME_DOT11_MODE_11BE);
    check(QDF_PASSTHRU_MODE,2437,0,31,true);
    check(QDF_PASSTHRU_MODE,2437,0,21,true);
    check(QDF_PASSTHRU_MODE,2437,1,32,false);
    check(QDF_PASSTHRU_MODE,5180,0,31,false);
    check(QDF_PASSTHRU_MODE,2484,0,2,false);
    check(QDF_STA_MODE,2437,0,31,false);
    check(QDF_MONITOR_MODE,2437,0,31,false);
    struct device d = {0};
''' + checks + '''
    assert(wlan_hdd_wondertap_register_ops(&d)==0);
    wlan_hdd_wondertap_fault();
''' + after_fault + '''
    assert(wlan_hdd_wondertap_register_ops(&d)==-EIO);
    assert(d.registered==1);
}
'''
    subprocess.run(['cc', '-std=c11','-Wall','-Werror','-x','c','-','-o',temp/'check'],
                   input=code, text=True, check=True)
    subprocess.run([temp/'check'], check=True)
    if ezjb:
        print('PASS firmware ID gating, single init attempt, post-fault runtime suspend deferral')
    print('PASS translated mode, channel 6 WMI mode 21, legacy/STA/monitor/5 GHz/40 MHz unchanged, fault blocks rebinding')
