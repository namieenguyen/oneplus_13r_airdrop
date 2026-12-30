// SPDX-License-Identifier: GPL-2.0-only
/* CPH2645 .500 only. One operation per load, under the Action/WebUI lock.
 * Based on the memory lifecycle in OnePlus cnss2/{pci,qmi}.c and MHI host
 * boot.c. No address inputs, symbol lookups, PCI resets or firmware writes.
 */
#define pr_fmt(fmt) "kiwi_cache: " fmt
#include <linux/module.h>
#include <linux/crc32.h>
#include "pci.h"

/* Cross-checked against the captured modules. Refuse other header layouts. */
#define CHECK(t, f, n) static_assert(offsetof(struct t, f) == n)
CHECK(pci_dev, dev, 0xd0);
CHECK(cnss_pci_data, driver_ops, 0x28);
CHECK(cnss_pci_data, mhi_ctrl, 0x158);
CHECK(cnss_plat_data, driver_state, 0x220);
CHECK(cnss_plat_data, fw_build_id, 0x668);
CHECK(cnss_plat_data, fw_mem, 0x6f8);
CHECK(cnss_plat_data, m3_mem, 0xf18);
CHECK(cnss_plat_data, cal_mem, 0xfe0);
CHECK(cnss_plat_data, driver_ops_lock, 0x1938);
CHECK(cnss_plat_data, powered_on, 0x1991);
CHECK(mhi_controller, seg_len, 0x78);
CHECK(mhi_controller, fbc_image, 0x88);
CHECK(mhi_controller, tme_supported_image, 0x98);
CHECK(mhi_controller, pm_mutex, 0x148);
CHECK(mhi_controller, pm_state, 0x184);
CHECK(mhi_controller, img_pre_alloc, 0x294);
static_assert(sizeof(struct cnss_fw_mem) == 40);

static unsigned int mode;
module_param(mode, uint, 0400);
MODULE_PARM_DESC(mode, "0 check stock, 1 release stock, 2 check EZJB, 3 release EZJB");
static unsigned int ddr_bytes;
module_param(ddr_bytes, uint, 0400);
MODULE_PARM_DESC(ddr_bytes, "Measured while active, required unchanged at release");
#define STOCK_BYTES 6352960U
#define EZJB_BYTES 6451264U
#define PHY_BYTES 299660U
#define DISABLED BIT(0) /* drivers/bus/mhi/host/internal.h MHI_PM_DISABLE */

static bool table_fits(struct mhi_controller *m)
{
	struct image_info *img = m->fbc_image;
	unsigned int i, n, skip;

	if (!m->fw_image || strcmp(m->fw_image, "kiwi/amss20.bin") ||
	    !m->img_pre_alloc || !m->fbc_download || m->seg_len != SZ_512K ||
	    m->sbl_size != SZ_512K || !img || !img->mhi_buf)
		return false;

	/* The vector is the last entry, never a data segment. The MHI loader
	 * rewrites every data vector, including the final partial segment.
	 */
	skip = m->tme_supported_image ? SZ_512K : 0;
	n = DIV_ROUND_UP(STOCK_BYTES - skip, SZ_512K);
	if (n != DIV_ROUND_UP(EZJB_BYTES - skip, SZ_512K) ||
	    img->entries != n + 1 || !img->bhi_vec ||
	    img->bhi_vec != img->mhi_buf[n].buf ||
	    img->mhi_buf[n].len != n * 2 * sizeof(u64))
		return false;
	for (i = 0; i < n; i++)
		if (!img->mhi_buf[i].buf || img->mhi_buf[i].len != SZ_512K)
			return false;
	return true;
}

static bool identity_ok(struct device *dev, bool ezjb)
{
	const char *want = ezjb ?
		"WLAN.HMT.2.0.c3-01013-QCAHMTSWPL_V1.0_V2.0_SILICONZ-1.168922.80.191481.3" :
		"WLAN.HMT.2.0-01788-QCAHMTSWPL_V1.0_V2.0_SILICONZ-1.47422.35.62251.89";
	const char prefix[] = "QC_IMAGE_VERSION_STRING=";
	struct cnss_soc_info info = {};
	const char *id = info.fw_build_id;

	if (cnss_get_soc_info(dev, &info) || info.device_version.major_version != 2)
		return false;
	if (!strncmp(id, prefix, sizeof(prefix) - 1))
		id += sizeof(prefix) - 1;
	return !strcmp(id, want);
}

static bool segments_ok(struct cnss_plat_data *p)
{
	struct cnss_mem_segment seg[2] = {};
	struct cnss_fw_mem *fw = p->fw_mem;
	u32 n, i;

	if (cnss_get_mem_seg_count(CNSS_REMOTE_MEM_TYPE_FW, &n))
		return false;
	if (n != ARRAY_SIZE(seg) || p->fw_mem_seg_len != n ||
	    cnss_get_mem_segment_info(CNSS_REMOTE_MEM_TYPE_FW, seg, n)) {
		pr_err("Expected DDR and calibration only, CNSS reports %u segments\n", n);
		return false;
	}
	for (i = 0; i < n; i++) {
		if (!seg[i].va || !seg[i].pa || !seg[i].size ||
		    fw[i].size != seg[i].size || fw[i].va != seg[i].va ||
		    fw[i].pa != seg[i].pa)
			return false;
	}
	pr_info("DDR %zu, calibration %zu, PHY %zu bytes\n",
		fw[0].size, fw[1].size, p->m3_mem.size);
	/* Only accept the two-segment calibration profile from the reference.
	 * Never substitute the S23's stock DDR size for a 13R allocation. */
	return fw[0].type == CNSS_MEM_TYPE_DDR && fw[0].size <= UINT_MAX &&
	       fw[1].size == 0x810000 &&
	       !(fw[0].attrs & ~DMA_ATTR_FORCE_CONTIGUOUS) &&
	       fw[1].type == CNSS_MEM_CAL_V01 && p->cal_mem == &fw[1] &&
	       fw[0].va != fw[1].va && fw[0].pa != fw[1].pa &&
	       p->m3_mem.va && p->m3_mem.pa && p->m3_mem.size == PHY_BYTES &&
	       p->m3_mem.va != fw[0].va && p->m3_mem.va != fw[1].va &&
	       p->m3_mem.pa != fw[0].pa && p->m3_mem.pa != fw[1].pa;
}

static bool state_ok(struct cnss_pci_data *pci, bool release)
{
	struct cnss_plat_data *p = pci->plat_priv;
	unsigned long state = READ_ONCE(p->driver_state);
	const unsigned long stable = BIT(CNSS_PCI_PROBE_DONE) |
		BIT(CNSS_COLD_BOOT_CAL_DONE) | BIT(CNSS_FS_READY);
	const unsigned long busy = BIT(CNSS_IN_COLD_BOOT_CAL) |
		BIT(CNSS_DRIVER_LOADING) | BIT(CNSS_DRIVER_UNLOADING) |
		BIT(CNSS_DRIVER_IDLE_RESTART) | BIT(CNSS_DRIVER_IDLE_SHUTDOWN) |
		BIT(CNSS_DRIVER_RECOVERY) | BIT(CNSS_FW_BOOT_RECOVERY) |
		BIT(CNSS_DEV_ERR_NOTIFY) | BIT(CNSS_IN_SUSPEND_RESUME) |
		BIT(CNSS_IN_REBOOT) | BIT(CNSS_IN_PANIC) | BIT(CNSS_WLAN_HW_DISABLED);
	const unsigned long online = BIT(CNSS_DRIVER_REGISTERED) |
		BIT(CNSS_FW_READY) | BIT(CNSS_FW_MEM_READY) |
		BIT(CNSS_DRIVER_PROBED) | BIT(CNSS_QMI_WLFW_CONNECTED);

	if ((state & stable) != stable || (state & busy) ||
	    p->ramdump_info_v2.dump_data_valid || pci->pci_link_down_ind)
		return false;
	if (!release)
		return pci->driver_ops && p->powered_on && (state & online) == online;
	return !pci->driver_ops && !p->powered_on && (state & BIT(CNSS_POWER_OFF)) &&
	       !(state & online) && !pci->pci_link_state && !pci->mhi_state &&
	       READ_ONCE(pci->mhi_ctrl->pm_state) == DISABLED;
}

static int check_cache(struct cnss_pci_data *pci)
{
	struct cnss_plat_data *p = pci->plat_priv;
	struct device *dev = &pci->pci_dev->dev;
	struct cnss_fw_mem *ddr = &p->fw_mem[0], *phy = &p->m3_mem;
	bool ezjb = mode >= 2, release = mode & 1;
	u32 expected = ezjb ? 0xe0fa3f9e : 0x467e0c18;

	if (!state_ok(pci, release)) {
		pr_err("Unexpected CNSS power or driver state for mode %u\n", mode);
		return -EBUSY;
	}
	if (!identity_ok(dev, ezjb)) {
		pr_err("Unexpected hardware or QMI firmware ID\n");
		return -EINVAL;
	}
	if (!table_fits(pci->mhi_ctrl)) {
		pr_err("Unexpected MHI image or table geometry\n");
		return -EINVAL;
	}
	if (!segments_ok(p)) {
		pr_err("Unsupported CNSS memory profile\n");
		return -EINVAL;
	}
	/* The shell verifies SHA-256 of both files. CRC here detects a stale
	 * in-memory PHY of identical size, independent of the mounted path.
	 */
	if ((crc32_le(~0U, phy->va, PHY_BYTES) ^ ~0U) != expected)
		return -ESTALE;
	if (!release) {
		ddr_bytes = ddr->size;
		return 0;
	}
	if (!ddr_bytes || ddr_bytes != ddr->size || !state_ok(pci, true))
		return -EBUSY;

	/* Match cnss_pci_free_fw_mem and cnss_pci_free_m3_mem. QMI supplies
	 * the next DDR request. Keep the board's calibration allocation alive.
	 */
	dma_free_attrs(dev, ddr->size, ddr->va, ddr->pa, ddr->attrs);
	memset(ddr, 0, sizeof(*ddr));
	dma_free_coherent(dev, phy->size, phy->va, phy->pa);
	memset(phy, 0, sizeof(*phy));
	return 0;
}

static int __init kiwi_cache_init(void)
{
	struct mhi_controller *m;
	struct cnss_pci_data *pci;
	struct cnss_plat_data *p;
	struct device *dev;
	int ret = -ENODEV;

	if (mode > 3)
		return -EINVAL;
	m = mhi_bdf_to_controller(0, 1, 0, 0x1107);
	if (!m || !m->cntrl_dev)
		return -ENODEV;
	dev = m->cntrl_dev;
	if (!device_trylock(dev))
		return -EBUSY;
	if (!dev->bus || strcmp(dev->bus->name, "pci") ||
	    strcmp(dev_driver_string(dev), "cnss_pci") ||
	    to_pci_dev(dev)->vendor != 0x17cb || to_pci_dev(dev)->device != 0x1107)
		goto unlock;
	pci = cnss_get_pci_priv(to_pci_dev(dev));
	if (!pci || pci->pci_dev != to_pci_dev(dev) || pci->mhi_ctrl != m)
		goto unlock;
	p = pci->plat_priv;
	if (!p || p->bus_priv != pci || p->device_id != 0x1107)
		goto unlock;
	ret = -EBUSY;
	if (!mutex_trylock(&p->driver_ops_lock))
		goto unlock;
	if (mutex_trylock(&m->pm_mutex)) {
		ret = check_cache(pci);
		mutex_unlock(&m->pm_mutex);
	}
	mutex_unlock(&p->driver_ops_lock);
unlock:
	device_unlock(dev);
	pr_info("mode %u result %d\n", mode, ret);
	return ret;
}

static void __exit kiwi_cache_exit(void) {}
module_init(kiwi_cache_init);
module_exit(kiwi_cache_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("CPH2645 .500 KIWI on-demand firmware cache validation and release");
