// SPDX-License-Identifier: GPL-2.0-only
/*
 * Orient-Chip OCP8178 backlight, dimmed over one GPIO (1-wire).
 *
 * Timings and the level table are from ClockworkPi's 5.15 driver
 * (Code/Kernel/v0.6); their /proc/driver/backlight file is gone, use
 * /sys/class/backlight.
 */

#include <linux/backlight.h>
#include <linux/delay.h>
#include <linux/gpio/consumer.h>
#include <linux/irqflags.h>
#include <linux/mod_devicetable.h>
#include <linux/module.h>
#include <linux/platform_device.h>
#include <linux/property.h>

#define OCP8178_ADDR	0x72

/* microseconds */
#define T_DETECT_DELAY	200
#define T_DETECT	500
#define T_DETECT_WINDOW	1000
#define T_START		10
#define T_END		10
#define T_BIT_SHORT	10
#define T_BIT_LONG	50

static const u8 ocp8178_levels[] = { 0, 1, 4, 8, 12, 16, 20, 24, 28, 31 };

/* The chip listens on the wire only if this pulse follows its power-up */
static void ocp8178_enter_1wire(struct gpio_desc *gpio)
{
	unsigned long flags;

	gpiod_set_value(gpio, 0);
	usleep_range(3000, 4000);

	local_irq_save(flags);
	gpiod_set_value(gpio, 1);
	udelay(T_DETECT_DELAY);
	gpiod_set_value(gpio, 0);
	udelay(T_DETECT);
	gpiod_set_value(gpio, 1);
	udelay(T_DETECT_WINDOW);
	local_irq_restore(flags);
}

/* interrupts off */
static void ocp8178_send(struct gpio_desc *gpio, u8 byte)
{
	int i;

	gpiod_set_value(gpio, 1);
	udelay(T_START);
	for (i = 7; i >= 0; i--) {
		bool one = byte & BIT(i);

		gpiod_set_value(gpio, 0);
		udelay(one ? T_BIT_SHORT : T_BIT_LONG);
		gpiod_set_value(gpio, 1);
		udelay(one ? T_BIT_LONG : T_BIT_SHORT);
	}
	gpiod_set_value(gpio, 0);
	udelay(T_END);
}

static int ocp8178_update_status(struct backlight_device *bl)
{
	struct gpio_desc *gpio = bl_get_data(bl);
	unsigned long flags;

	local_irq_save(flags);
	ocp8178_send(gpio, OCP8178_ADDR);
	ocp8178_send(gpio, ocp8178_levels[backlight_get_brightness(bl)]);
	gpiod_set_value(gpio, 1);
	local_irq_restore(flags);

	return 0;
}

static const struct backlight_ops ocp8178_ops = {
	.options	= BL_CORE_SUSPENDRESUME,
	.update_status	= ocp8178_update_status,
};

static int ocp8178_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	struct backlight_properties props = {
		.type = BACKLIGHT_RAW,
		.max_brightness = ARRAY_SIZE(ocp8178_levels) - 1,
	};
	struct backlight_device *bl;
	struct gpio_desc *gpio;
	u32 level = 5;

	gpio = devm_gpiod_get(dev, "control", GPIOD_OUT_HIGH);
	if (IS_ERR(gpio))
		return dev_err_probe(dev, PTR_ERR(gpio), "no control gpio\n");

	device_property_read_u32(dev, "default-brightness-level", &level);
	props.brightness = min_t(u32, level, props.max_brightness);

	ocp8178_enter_1wire(gpio);

	bl = devm_backlight_device_register(dev, "gameshell", dev, gpio,
					    &ocp8178_ops, &props);
	if (IS_ERR(bl))
		return dev_err_probe(dev, PTR_ERR(bl), "registration failed\n");

	platform_set_drvdata(pdev, bl);

	return backlight_update_status(bl);
}

static const struct of_device_id ocp8178_of_match[] = {
	{ .compatible = "ocp,ocp8178" },
	{ /* sentinel */ }
};
MODULE_DEVICE_TABLE(of, ocp8178_of_match);

static struct platform_driver ocp8178_driver = {
	.driver = {
		.name = "ocp8178-backlight",
		.of_match_table = ocp8178_of_match,
	},
	.probe = ocp8178_probe,
};
module_platform_driver(ocp8178_driver);

MODULE_DESCRIPTION("OCP8178 1-wire backlight driver");
MODULE_LICENSE("GPL");
