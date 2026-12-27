-- Match the 10 px bar inset. Adjacent tiles each supply half the gap.
hl.config({
	cursor = { zoom_factor = 1 },
	general = {
		gaps_in = 5,
		gaps_out = 10,
		border_size = 2,

		-- Nord fallback before Noctalia applies the selected palette.
		col = {
			active_border = { colors = { "rgba(88c0d0ff)", "rgba(81a1c1ff)" }, angle = 45 },
			inactive_border = "rgba(4c566a99)",
		},

		resize_on_border = false,
		allow_tearing = false,
		layout = "dwindle",
	},

	decoration = {
		rounding = 0,

		-- Keep text opaque and let each app control its background.
		active_opacity = 1.0,
		inactive_opacity = 1.0,
		dim_inactive = true,
		dim_strength = 0.06,

		shadow = {
			enabled = true,
			range = 5,
			render_power = 3,
			color = 0x662e3440,
		},

		blur = {
			enabled = true,
			size = 3,
			passes = 1,
			vibrancy = 0.1696,
		},
	},

	animations = {
		enabled = true,
	},
})
