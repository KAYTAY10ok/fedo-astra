-- Everyday set: present, but out of the way within a quarter of a second.
hl.config({ animations = { enabled = true } })

hl.curve("glide", { type = "bezier", points = { { 0.2, 0.9 }, { 0.25, 1.0 } } })
hl.curve("dusk", { type = "bezier", points = { { 0.4, 0.0 }, { 0.2, 1.0 } } })

hl.animation({ leaf = "global", enabled = true, speed = 4, bezier = "glide" })
hl.animation({ leaf = "windows", enabled = true, speed = 3.6, bezier = "glide" })
hl.animation({ leaf = "windowsIn", enabled = true, speed = 3.6, bezier = "glide", style = "popin 90%" })
hl.animation({ leaf = "windowsOut", enabled = true, speed = 2.6, bezier = "dusk", style = "popin 92%" })
hl.animation({ leaf = "border", enabled = true, speed = 5, bezier = "glide" })
hl.animation({ leaf = "fade", enabled = true, speed = 3, bezier = "dusk" })
hl.animation({ leaf = "layers", enabled = true, speed = 3.2, bezier = "glide", style = "fade" })
hl.animation({ leaf = "workspaces", enabled = true, speed = 4, bezier = "glide", style = "slidefade 14%" })
hl.animation({ leaf = "specialWorkspace", enabled = true, speed = 3.6, bezier = "glide", style = "slidefadevert 20%" })
