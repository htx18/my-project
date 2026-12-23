addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end

disp('=== Testing clean_single_rectangle logic directly on step2 model ===');
model = mphload('d:\资料-重整\学习资料\重整再生器\tmp\step2_decoupled_verified.mph');

% 1. 移除额外几何特征，保留 r1
model.geom('geom1').feature.remove('r2');
model.geom('geom1').feature.remove('r3');
model.geom('geom1').feature.remove('ls1');
model.geom('geom1').feature.remove('ls2');
model.geom('geom1').run;
disp('Geometry finalized with single r1!');

% 2. 父物理场绑定到新 Domain 1
model.physics('dl').selection.set([1]);
model.physics('tds').selection.set([1]);
model.physics('tds2').selection.set([1]);
model.physics('ht').selection.set([1]);

% 3. 边界重新对齐 (1~4)
model.physics('dl').feature('inl1').selection.set([4]);
model.physics('dl').feature('out2').selection.set([1]);
try model.physics('dl').feature('out1').active(false); catch; end

model.physics('tds').feature('in1').selection.set([4]);
model.physics('tds').feature('out1').selection.set([1]);

model.physics('tds2').feature('in1').selection.set([3]);
model.physics('tds2').feature('out1').selection.set([2]);

try model.physics('ht').feature('ifl1').selection.set([3]); catch; end
try model.physics('ht').feature('ifl2').selection.set([4]); catch; end
try model.physics('ht').feature('ofl1').selection.set([1, 2]); catch; end

% 4. 网格与求解
model.mesh('mesh1').run;
disp('Mesh run done!');

model.sol('sol1').runAll;
disp('sol1.runAll finished!');

T = mpheval(model, 'T');
disp(['RESULT: T points = ', num2str(length(T.d1))]);

exit;
