/* Can this emulator be started by RetroArch? Everything it needs must be found at once. Prints what it says about itself. */
#include <dlfcn.h>
#include <stdio.h>
struct info { const char *name, *version, *types; _Bool needs_path, no_unpacking; };
int main(int n, char **arg)
{
	struct info i = {0};
	void *so = dlopen(arg[1], RTLD_NOW);
	if (!so) { puts(dlerror()); return 1; }
	unsigned (*api)(void) = dlsym(so, "retro_api_version");
	void (*about)(struct info *) = dlsym(so, "retro_get_system_info");
	if (!api || !about) { puts("not an emulator for RetroArch"); return 1; }
	about(&i);
	printf("%u|%s|%s|%s\n", api(), i.name, i.version, i.types);
	return 0;
}
