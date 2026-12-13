// SPDX-License-Identifier: GPL-2.0
/*
 * ClockworkPi GameShell (CPI3) 2.7" 320x240 panel (Startek KD027).
 *
 * Pixels arrive over parallel RGB; a 3-wire SPI bus sets up the controller.
 * Replaces ClockworkPi's kd027_lcd.c platform driver and its panel-simple
 * entry. Register values and timings are theirs (Code/Kernel/v0.6).
 */

#include <linux/delay.h>
#include <linux/gpio/consumer.h>
#include <linux/media-bus-format.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/spi/spi.h>

#include <drm/drm_modes.h>
#include <drm/drm_panel.h>

#define CPI3_REG_STANDBY	0x2b

struct cpi3_panel {
	struct drm_panel panel;
	struct spi_device *spi;
	struct gpio_desc *reset;
};

static const u8 cpi3_init_seq[][2] = {
	{ CPI3_REG_STANDBY, 0x01 },	/* leave standby */
	{ 0x00, 0x07 },
	{ 0x0c, 0x27 },
	{ 0x16, 0x04 },
};

static const struct drm_display_mode cpi3_mode = {
	.clock = 5800,
	.hdisplay = 320,
	.hsync_start = 320 + 6,
	.hsync_end = 320 + 6 + 2,
	.htotal = 320 + 6 + 2 + 60,
	.vdisplay = 240,
	.vsync_start = 240 + 2,
	.vsync_end = 240 + 2 + 2,
	.vtotal = 240 + 2 + 2 + 6,
	.width_mm = 55,
	.height_mm = 41,
	.flags = DRM_MODE_FLAG_PVSYNC | DRM_MODE_FLAG_PHSYNC,
	.type = DRM_MODE_TYPE_DRIVER | DRM_MODE_TYPE_PREFERRED,
};

static inline struct cpi3_panel *to_cpi3(struct drm_panel *panel)
{
	return container_of(panel, struct cpi3_panel, panel);
}

static int cpi3_write(struct cpi3_panel *ctx, u8 reg, u8 val)
{
	const u8 buf[2] = { reg, val };

	return spi_write(ctx->spi, buf, sizeof(buf));
}

static int cpi3_init_regs(struct cpi3_panel *ctx)
{
	int i, ret;

	for (i = 0; i < ARRAY_SIZE(cpi3_init_seq); i++) {
		ret = cpi3_write(ctx, cpi3_init_seq[i][0], cpi3_init_seq[i][1]);
		if (ret) {
			dev_err(&ctx->spi->dev, "register setup failed: %d\n", ret);
			return ret;
		}
	}

	return 0;
}

static int cpi3_prepare(struct drm_panel *panel)
{
	return cpi3_init_regs(to_cpi3(panel));
}

static int cpi3_enable(struct drm_panel *panel)
{
	int ret;

	/* Again, now that the pixel clock runs: whether the controller needs
	 * the clock to latch these is not documented, and repeating is free.
	 */
	ret = cpi3_init_regs(to_cpi3(panel));
	if (ret)
		return ret;

	msleep(50);	/* a few good frames before the backlight comes on */
	return 0;
}

static int cpi3_disable(struct drm_panel *panel)
{
	return cpi3_write(to_cpi3(panel), CPI3_REG_STANDBY, 0x00);
}

static int cpi3_get_modes(struct drm_panel *panel,
			  struct drm_connector *connector)
{
	/* 18 data lines are wired, but RGB666 would switch on the display
	 * controller's dithering, which changes pixels from frame to frame.
	 * Say 24 bits, as ClockworkPi did, so that cannot look like flicker.
	 */
	static const u32 bus_format = MEDIA_BUS_FMT_RGB888_1X24;
	struct drm_display_mode *mode;

	mode = drm_mode_duplicate(connector->dev, &cpi3_mode);
	if (!mode)
		return -ENOMEM;

	drm_mode_set_name(mode);
	drm_mode_probed_add(connector, mode);

	connector->display_info.bpc = 8;
	connector->display_info.width_mm = cpi3_mode.width_mm;
	connector->display_info.height_mm = cpi3_mode.height_mm;
	drm_display_info_set_bus_formats(&connector->display_info, &bus_format, 1);

	return 1;
}

static const struct drm_panel_funcs cpi3_funcs = {
	.prepare	= cpi3_prepare,
	.enable		= cpi3_enable,
	.disable	= cpi3_disable,
	.get_modes	= cpi3_get_modes,
};

static int cpi3_probe(struct spi_device *spi)
{
	struct device *dev = &spi->dev;
	struct cpi3_panel *ctx;
	int ret;

	ctx = devm_drm_panel_alloc(dev, struct cpi3_panel, panel, &cpi3_funcs,
				   DRM_MODE_CONNECTOR_DPI);
	if (IS_ERR(ctx))
		return PTR_ERR(ctx);

	ctx->spi = spi;
	spi_set_drvdata(spi, ctx);

	/* Only ever released, never pulsed, as on ClockworkOS */
	ctx->reset = devm_gpiod_get(dev, "reset", GPIOD_OUT_LOW);
	if (IS_ERR(ctx->reset))
		return dev_err_probe(dev, PTR_ERR(ctx->reset), "no reset gpio\n");

	ret = drm_panel_of_backlight(&ctx->panel);
	if (ret)
		return dev_err_probe(dev, ret, "no backlight\n");

	drm_panel_add(&ctx->panel);
	dev_info(dev, "GameShell panel registered\n");

	return 0;
}

static void cpi3_remove(struct spi_device *spi)
{
	struct cpi3_panel *ctx = spi_get_drvdata(spi);

	drm_panel_remove(&ctx->panel);
}

static const struct of_device_id cpi3_of_match[] = {
	{ .compatible = "clockwork,cpi3-panel" },
	{ /* sentinel */ }
};
MODULE_DEVICE_TABLE(of, cpi3_of_match);

static const struct spi_device_id cpi3_ids[] = {
	{ "cpi3-panel" },
	{ /* sentinel */ }
};
MODULE_DEVICE_TABLE(spi, cpi3_ids);

static struct spi_driver cpi3_driver = {
	.driver = {
		.name = "panel-clockwork-cpi3",
		.of_match_table = cpi3_of_match,
	},
	.id_table = cpi3_ids,
	.probe = cpi3_probe,
	.remove = cpi3_remove,
};
module_spi_driver(cpi3_driver);

MODULE_DESCRIPTION("ClockworkPi GameShell (CPI3) LCD panel driver");
MODULE_LICENSE("GPL");
