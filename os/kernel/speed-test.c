// SPDX-License-Identifier: GPL-3.0-only
/*
 * Does the processor still calculate correctly? The same sums on all four cores, again and again. Too fast a processor
 * does not always stop: it may go on and get something wrong.
 *
 *   speed-test sums                                  each set once on every core; prints the four sums if all cores agree
 *   speed-test run <int> <float> <neon> <memory>     rounds of about half a second until its input is closed; "round <n>"
 *                                                    after each, or "wrong <core> <kind>" and the end
 *
 * All cores stop together for a moment after each round and start again together: that jump is hard on the voltage.
 */
#define _GNU_SOURCE
#include <arm_neon.h>
#include <math.h>
#include <pthread.h>
#include <sched.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define CORES 4
#define KINDS 4
#define WORDS (4 << 20 >> 2)		/* 4 MB for each core: more than the caches hold */
#define PAUSE 50000			/* microseconds */

static const char *const NAME[KINDS] = { "int", "float", "neon", "memory" };
static volatile uint32_t seed = 0x9e3779b9;	/* volatile: the compiler must not do the sums itself */
static uint32_t *memory[CORES][2];
static uint32_t found[CORES][KINDS], wanted[KINDS];
static pthread_barrier_t together;
static int again;

static uint32_t integers(void)
{
	uint32_t x = seed, sum = 0;

	for (uint32_t i = 0; i < 16000000; i++) {
		x = x * 1664525 + 1013904223;
		x ^= x >> 13;
		sum += x;
	}
	return sum ^ x;
}

static uint32_t floats(void)
{
	double x = seed, sum = 0;
	uint64_t bits;

	for (int i = 1; i < 2500000; i++) {
		x = sqrt(x * 1.7320508 + i);
		sum += x / 3.0;
	}
	memcpy(&bits, &sum, sizeof(bits));
	return bits ^ bits >> 32;
}

static uint32_t neon(void)
{
	uint32x4_t n[4], step = vdupq_n_u32(2654435761u);
	float32x4_t f[4], less = vdupq_n_f32(0.99951f);
	uint32_t out[4];

	for (int i = 0; i < 4; i++) {
		n[i] = vdupq_n_u32(seed + i);
		f[i] = vdupq_n_f32(1.0f + i);
	}
	for (int i = 0; i < 3000000; i++) {
		uint32x4_t add = vdupq_n_u32(i);
		float32x4_t part = vdupq_n_f32(i & 1023);

		for (int k = 0; k < 4; k++) {
			n[k] = vmlaq_u32(add, n[k], step);
			f[k] = vmlaq_f32(part, f[k], less);
		}
	}
	for (int k = 0; k < 4; k++)
		n[0] = veorq_u32(vaddq_u32(n[0], n[k]), vreinterpretq_u32_f32(f[k]));
	vst1q_u32(out, n[0]);
	return out[0] ^ out[1] * 3 ^ out[2] * 5 ^ out[3] * 7;
}

static uint32_t through_memory(int core)
{
	uint32_t *a = memory[core][0], *b = memory[core][1], x = seed, sum = 0;

	for (int pass = 0; pass < 2; pass++) {
		for (int i = 0; i < WORDS; i++) {
			x = x * 69069 + 1;
			a[i] = x;
		}
		memcpy(b, a, WORDS * sizeof(*a));
		for (int i = 0; i < WORDS; i++)
			sum = (sum << 1 | sum >> 31) + b[i];
	}
	return sum;
}

static uint32_t calculate(int core, int kind)
{
	switch (kind) {
	case 0: return integers();
	case 1: return floats();
	case 2: return neon();
	default: return through_memory(core);
	}
}

static void *work(void *arg)
{
	int core = (int)(intptr_t)arg;
	unsigned int round = 0;
	cpu_set_t only;

	CPU_ZERO(&only);
	CPU_SET(core, &only);
	sched_setaffinity(0, sizeof(only), &only);
	do {
		for (int kind = 0; kind < KINDS; kind++) {
			uint32_t sum = calculate(core, kind);

			found[core][kind] = sum;
			if (again && sum != wanted[kind]) {
				flockfile(stdout);	/* never given back: the first one ends it */
				printf("wrong %d %s\n", core, NAME[kind]);
				fflush(stdout);
				_exit(1);
			}
		}
		round++;
		if (pthread_barrier_wait(&together) == PTHREAD_BARRIER_SERIAL_THREAD && again) {
			printf("round %u\n", round);
			fflush(stdout);
		}
		if (again) {
			usleep(PAUSE);
			pthread_barrier_wait(&together);
		}
	} while (again);
	return NULL;
}

int main(int n, char **arg)
{
	pthread_t core[CORES];
	char c;

	again = n == 2 + KINDS && !strcmp(arg[1], "run");
	if (!again && !(n == 2 && !strcmp(arg[1], "sums")))
		goto usage;
	for (int k = 0; again && k < KINDS; k++) {
		char *end;

		wanted[k] = strtoul(arg[2 + k], &end, 16);
		if (*end || end == arg[2 + k])
			goto usage;
	}
	for (int i = 0; i < CORES; i++)
		for (int k = 0; k < 2; k++)
			if (!(memory[i][k] = malloc(WORDS * sizeof(uint32_t)))) {
				puts("no memory");
				return 1;
			}
	pthread_barrier_init(&together, NULL, CORES);
	for (int i = 0; i < CORES; i++)
		if (pthread_create(&core[i], NULL, work, (void *)(intptr_t)i)) {
			puts("no threads");
			return 1;
		}
	if (again) {		/* it must not outlive whoever started it */
		while (read(0, &c, 1) > 0)
			;
		_exit(0);
	}
	for (int i = 0; i < CORES; i++)
		pthread_join(core[i], NULL);
	for (int i = 1; i < CORES; i++)
		if (memcmp(found[0], found[i], sizeof(found[0]))) {
			puts("wrong");
			return 1;
		}
	printf("%08x %08x %08x %08x\n", found[0][0], found[0][1], found[0][2], found[0][3]);
	return 0;

usage:
	fputs("usage: speed-test sums | run <int> <float> <neon> <memory>\n", stderr);
	return 2;
}
