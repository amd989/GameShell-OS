"""The lock around the one message slot to Crust: the real code out of the patches, run by four threads that stand in for the
four cores. With two cores inside, a core's "switch me off" can be overwritten and the GameShell never goes to sleep."""
import re
import shutil
import subprocess

import pytest

from conftest import SRC

FILE = "arch/arm/cpu/armv7/sunxi/psci-scpi.c"
AROUND = r"""
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sched.h>
typedef uint32_t u32;
#define __secure
#define __secure_data
#define BIT(n) (1u << (n))
#define ARRAY_SIZE(a) (sizeof(a) / sizeof((a)[0]))
#define MPIDR_AFFLVL0(mpidr) ((mpidr) & 0xf)
static __thread u32 core;
static __thread unsigned seed;
static u32 scpi_read_mpidr(void) { return 0x80000000 | core; }
static void any_moment(void) { if (!(rand_r(&seed) & 3)) sched_yield(); }
static u32 readl(const void *a) { any_moment(); return __atomic_load_n((const u32 *)a, __ATOMIC_SEQ_CST); }
static void writel(u32 v, void *a) { any_moment(); __atomic_store_n((u32 *)a, v, __ATOMIC_SEQ_CST); }
#define dsb() __sync_synchronize()
/* the message box: always empty here */
static u32 box;
#define REMOTE_IRQ_STAT_REG (&box)
#define LOCAL_IRQ_STAT_REG (&box)
#define MSG_STAT_REG(n) (&box)
#define MSG_DATA_REG(n) (&box)
#define RX_IRQ(n) 0
#define SCPI_TX_CHANNEL 0
#define SCPI_RX_CHANNEL 1
"""
RUN = r"""
static int inside, clashes, turns[4];
static void *one_core(void *n)
{
	core = (uintptr_t)n; seed = core + 1;
	for (int i = 0; i < 20000; i++) {
		scpi_begin_command();
		if (__atomic_add_fetch(&inside, 1, __ATOMIC_SEQ_CST) != 1)
			__atomic_add_fetch(&clashes, 1, __ATOMIC_SEQ_CST);
		sched_yield();
		__atomic_sub_fetch(&inside, 1, __ATOMIC_SEQ_CST);
		scpi_end_command();
		turns[core]++;
	}
	return NULL;
}
int main(void)
{
	pthread_t t[4];
	for (uintptr_t n = 0; n < 4; n++) pthread_create(&t[n], NULL, one_core, (void *)n);
	for (int n = 0; n < 4; n++) pthread_join(t[n], NULL);
	printf("clashes %d turns %d\n", clashes, turns[0] + turns[1] + turns[2] + turns[3]);
}
"""


def patched(tmp_path):
    for p in sorted((SRC / "sleep/uboot").glob("*.patch")):
        for part in re.split(r"(?=^diff --git )", p.read_text(), flags=re.M):
            if part.startswith("diff --git a/" + FILE):
                subprocess.run(["patch", "-s", "-p1"], input=part, text=True, cwd=tmp_path, check=True)
    return (tmp_path / FILE).read_text()


@pytest.mark.skipif(not shutil.which("gcc"), reason="no compiler for this computer")
def test_only_one_core_at_a_time_talks_to_crust(tmp_path):
    code = patched(tmp_path)
    # from the lock's own data up to the first function after begin, and the end
    begin = re.search(r"^static u32 __secure_data (?:(?!^static void __secure scpi_send_command).)*", code, re.M | re.S)[0]
    end = re.search(r"^static void __secure scpi_end_command.*?^}\n", code, re.M | re.S)[0]
    (tmp_path / "lock.c").write_text(AROUND + begin + end + RUN)
    subprocess.run(["gcc", "-O2", "-Wall", "-Werror", "-pthread", "-o", tmp_path / "lock", tmp_path / "lock.c"], check=True)
    out = subprocess.run([tmp_path / "lock"], capture_output=True, text=True, timeout=60, check=True).stdout
    assert out == "clashes 0 turns 80000\n"
