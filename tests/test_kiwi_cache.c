/* Host fixture for the real helper predicates and release sequence. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <errno.h>
#include <limits.h>
#include <string.h>
#include <stdio.h>
typedef uint64_t u64;
typedef uint32_t u32;
#define SZ_512K 524288U
#define BIT(x) (1UL << (x))
#define ARRAY_SIZE(x) (sizeof(x) / sizeof((x)[0]))
#define DIV_ROUND_UP(x,y) (((x)+(y)-1)/(y))
#define DMA_ATTR_FORCE_CONTIGUOUS BIT(6)
#define READ_ONCE(x) (x)
#define pr_info(...)
#define pr_err(...)
#define module_param(...)
#define MODULE_PARM_DESC(...)
#define CNSS_REMOTE_MEM_TYPE_FW 0
#define CNSS_MEM_TYPE_DDR 1
#define CNSS_MEM_CAL_V01 4
#include "states.h"
struct device { int dummy; };
struct pci_dev { struct device dev; };
struct buffer { void *buf; size_t len; };
struct image_info { struct buffer *mhi_buf; void *bhi_vec; unsigned int entries; };
struct mhi_controller {
    struct image_info *fbc_image;
    const char *fw_image;
    bool img_pre_alloc, fbc_download, tme_supported_image;
    size_t seg_len, sbl_size;
    u32 pm_state;
};
struct cnss_soc_info {
    char fw_build_id[129];
    struct { int major_version; } device_version;
};
struct cnss_mem_segment { size_t size; void *va; unsigned long pa; };
struct cnss_fw_mem { size_t size; void *va; unsigned long pa, type, attrs; };
struct cnss_plat_data {
    struct cnss_fw_mem fw_mem[2], m3_mem, *cal_mem;
    struct { bool dump_data_valid; } ramdump_info_v2;
    bool powered_on;
    unsigned long driver_state;
    u32 fw_mem_seg_len;
};
struct cnss_pci_data {
    struct cnss_plat_data *plat_priv;
    struct pci_dev *pci_dev;
    struct mhi_controller *mhi_ctrl;
    bool pci_link_down_ind, pci_link_state, driver_ops;
    unsigned long mhi_state;
};
static struct cnss_plat_data p;
static struct cnss_soc_info soc;
static int freed;
static u32 crc;
static int cnss_get_mem_seg_count(int type, u32 *n) { *n=p.fw_mem_seg_len; return type; }
static int cnss_get_mem_segment_info(int type, struct cnss_mem_segment *seg, u32 n) {
    for (int i=0;i<(int)n;i++) {
        seg[i]=(struct cnss_mem_segment){p.fw_mem[i].size,p.fw_mem[i].va,p.fw_mem[i].pa};
    }
    return type;
}
static int cnss_get_soc_info(struct device *dev, struct cnss_soc_info *info) {
    *info=soc; return !dev;
}
static u32 crc32_le(u32 seed, void *va, size_t size) {
    assert(va==p.m3_mem.va && size==299660 && seed==~0U);
    return ~crc;
}
static void dma_free_attrs(struct device *dev,size_t size,void *va,unsigned long pa,unsigned long attrs) {
    assert(dev && size==p.fw_mem[0].size && va==p.fw_mem[0].va && pa==1 && attrs==BIT(6));
    assert(freed++==0);
}
static void dma_free_coherent(struct device *dev,size_t size,void *va,unsigned long pa) {
    assert(dev && size==299660 && va==p.m3_mem.va && pa==3);
    assert(freed++==1);
}
#include "cache_logic.h"

/* Only descriptors are simulated. Keep actual capacity separate from the
 * firmware's requested size, as a DMA allocator would. */
#define STOCK_DDR 0x730000U
#define STOCK_CAL 0x810000U
#define GFP_KERNEL 0
#define CNSS_ASSERT(x) assert(x)
#define cnss_pr_dbg(...)
#define cnss_pr_err(...)
static size_t capacity;
static int allocations;
static void *dma_alloc_attrs(struct device *dev, size_t size, unsigned long *pa,
                             int flags, unsigned long attrs) {
    assert(dev && !flags && attrs == DMA_ATTR_FORCE_CONTIGUOUS);
    *pa = 4;
    capacity = size;
    allocations++;
    return &capacity;
}
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wsign-compare"
#include "allocator.h"
#pragma clang diagnostic pop

static void request_memory(struct cnss_pci_data *pci, size_t requested) {
    struct cnss_plat_data *plat_priv = pci->plat_priv;
    struct request {
        unsigned int mem_seg_len;
        struct { unsigned int type; size_t size; } mem_seg[2];
    } msg = {2, {{CNSS_MEM_TYPE_DDR, requested}, {CNSS_MEM_CAL_V01, STOCK_CAL}}};
    const struct request *ind_msg = &msg;
    unsigned int i;
    allocations = 0;
    capacity = STOCK_DDR;
#include "request.h"
    assert(!cnss_pci_alloc_fw_mem(pci));
    assert(p.fw_mem[0].size == requested);
    assert(p.cal_mem == &p.fw_mem[1] && p.cal_mem->va == &p && p.cal_mem->pa == 2);
}

int main(void) {
    struct pci_dev dev={0};
    struct buffer buf[14];
    struct image_info img={.mhi_buf=buf};
    struct mhi_controller m={&img,"kiwi/amss20.bin",true,true,false,SZ_512K,SZ_512K,0};
    struct cnss_pci_data pci={.plat_priv=&p,.pci_dev=&dev,.mhi_ctrl=&m};
    unsigned long stable=BIT(CNSS_COLD_BOOT_CAL_DONE)|BIT(CNSS_FS_READY)|BIT(CNSS_PCI_PROBE_DONE);
    unsigned long online=BIT(CNSS_DRIVER_REGISTERED)|BIT(CNSS_FW_READY)|BIT(CNSS_FW_MEM_READY)|
        BIT(CNSS_DRIVER_PROBED)|BIT(CNSS_QMI_WLFW_CONNECTED);
    for (int donor=0;donor<2;donor++) for (int tme=0;tme<2;tme++) {
        int n=13-tme;
        for (int i=0;i<=n;i++) buf[i]=(struct buffer){&buf[i],i==n ? n*16U : SZ_512K};
        m.tme_supported_image=tme;
        img.bhi_vec=buf[n].buf;
        img.entries=n+1;
        freed=0;
        mode=donor*2;
        crc=donor?0xe0fa3f9e:0x467e0c18;
        soc.device_version.major_version=2;
        strcpy(soc.fw_build_id, donor ?
          "QC_IMAGE_VERSION_STRING=WLAN.HMT.2.0.c3-01013-QCAHMTSWPL_V1.0_V2.0_SILICONZ-1.168922.80.191481.3":
          "WLAN.HMT.2.0-01788-QCAHMTSWPL_V1.0_V2.0_SILICONZ-1.47422.35.62251.89");
        p.fw_mem_seg_len=2;
        p.fw_mem[0]=(struct cnss_fw_mem){STOCK_DDR,&dev,1,1,BIT(6)};
        p.fw_mem[1]=(struct cnss_fw_mem){STOCK_CAL,&p,2,4,0};
        p.m3_mem=(struct cnss_fw_mem){299660,&m,3,0,0};
        p.cal_mem=&p.fw_mem[1];
        /* A different request updates the reported size without resizing
         * the retained allocation. Restore the measured profile for mode 0. */
        request_memory(&pci, STOCK_DDR + 4096);
        assert(!allocations && p.fw_mem[0].va == &dev && capacity < p.fw_mem[0].size);
        request_memory(&pci, STOCK_DDR);
        assert(!allocations && capacity == p.fw_mem[0].size);
        p.driver_state=stable|online;
        pci.driver_ops=p.powered_on=true;
        assert(!check_cache(&pci) && ddr_bytes==p.fw_mem[0].size && !freed);
        mode++;
        assert(check_cache(&pci)==-EBUSY);
        p.driver_state=stable|BIT(CNSS_POWER_OFF);
        pci.driver_ops=p.powered_on=false;
        m.pm_state=DISABLED;
#define REFUSE(field,value) do { __typeof__(field) old=(field); (field)=(value); \
    assert(check_cache(&pci)<0 && !freed); (field)=old; } while (0)
        REFUSE(img.entries,n);
        REFUSE(buf[n-1].len,4096);
        REFUSE(buf[n].len,0);
        REFUSE(m.pm_state,2);
        REFUSE(pci.mhi_state,1);
        REFUSE(pci.driver_ops,true);
        REFUSE(pci.pci_link_state,true);
        REFUSE(p.driver_state,p.driver_state|BIT(CNSS_DRIVER_RECOVERY));
        REFUSE(p.driver_state,p.driver_state|BIT(CNSS_IN_SUSPEND_RESUME));
        REFUSE(p.ramdump_info_v2.dump_data_valid,true);
        REFUSE(p.fw_mem_seg_len,3);
        REFUSE(p.fw_mem[1].size,4096);
        REFUSE(p.fw_mem[0].attrs,1);
        REFUSE(p.m3_mem.va,p.cal_mem->va);
        REFUSE(crc,0);
        REFUSE(soc.fw_build_id[0],'X');
        REFUSE(ddr_bytes,0);
        REFUSE(ddr_bytes,ddr_bytes+1);
        assert(!check_cache(&pci) && freed==2);
        assert(!p.m3_mem.va && !p.fw_mem[0].va && p.cal_mem->va==&p && m.img_pre_alloc);
        assert(check_cache(&pci)<0 && freed==2);
        request_memory(&pci, tme ? STOCK_DDR + 4096 : STOCK_DDR);
        assert(allocations == 1 && p.fw_mem[0].va == &capacity && capacity == p.fw_mem[0].size);
    }
    puts("PASS kernel helper logic for stock and donor, both MHI layouts, refusal paths and release order");
    puts("PASS OnePlus QMI and CNSS allocator simulation for retained and released DDR, calibration preserved");
}
