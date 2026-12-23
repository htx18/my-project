# Regenerator14.mph — mesh1 CURRENT feature settings

## `size` 大小 [MeshSizeDefault]
- table = cfd
- hmax = 0.0182
- hmin = 2.6E-4
- hcurve = 0.25
- hnarrow = 1
- hgrad = 1.1
- hauto = 3
- custom = off

## `edg1` 边 1 [Edge]
- selection(边界): [8]
- smoothcontrol = on
- smoothmaxiter = 4
- smoothmaxdepth = 4
- buildtime = 0
- buildinfox = on
- buildinfo = COMSOL 6.0.0.318 (win64)|2026-07-22T19:27:53.424253100
- buildnotex = off
- buildoutputx = off

## `copy1` 复制 1 [Copy]
- counter = 0
- mesh = mesh1
- buildsource = off
- dimension = 1
- copymethod = auto
- smoothcontrol = on
- smoothmaxiter = 4
- smoothmaxdepth = 4
- buildtime = 0
- buildinfox = on
- buildinfo = COMSOL 6.0.0.318 (win64)|2026-07-22T19:27:53.436213400
- buildnotex = off
- buildoutputx = off

## `map1` 映射 1 [Map]
- selection(域): [3, 4]
- smoothcontrol = on
- smoothmaxiter = 4
- smoothmaxdepth = 4
- adjustedgdistr = off
- buildtime = 0
- buildinfox = on
- buildinfo = COMSOL 6.0.0.318 (win64)|2026-07-22T19:27:53.452827800
- buildnotex = off
- buildoutputx = off

## `ftri3` 自由三角形网格 3 [FreeTri]
- selection(域): [3, 4]
- xscale = 1
- yscale = 1
- smoothcontrol = on
- smoothmaxiter = 4
- smoothmaxdepth = 4
- method = auto
- buildtime = 0
- buildinfox = on
- buildinfo = COMSOL 6.0.0.318 (win64)|2025-12-31T21:48:24.811220800
- buildnotex = off
- buildoutputx = off

## `size1` 大小 1 [Size]
- selection(域): [1, 2, 5]
- table = default
- hmax = 1.19
- hmaxactive = on
- hmin = 0.181
- hminactive = on
- hcurve = 1
- hcurveactive = on
- hnarrow = 0.9
- hnarrowactive = on
- hgrad = 2
- hgradactive = on
- hauto = 9
- custom = off

## `ftri2` 自由三角形网格 2 [FreeTri]
- selection(域): [1, 2, 5]
- xscale = 1
- yscale = 1
- smoothcontrol = on
- smoothmaxiter = 4
- smoothmaxdepth = 4
- method = auto
- buildtime = 0
- buildinfox = on
- buildinfo = COMSOL 6.0.0.318 (win64)|2025-12-31T21:43:36.650597
- buildnotex = off
- buildoutputx = off
