addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end
model = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified.mph');
disp('=== Checking info structure ===');
info = mphsolinfo(model, 'soltag', 'sol1');
disp(info);
disp('=== Checking dset1 details ===');
try
    dprops = model.result.dataset('dset1').properties;
    for k=1:length(dprops)
        pn = char(dprops(k));
        disp(['  dset1 prop: ', pn, ' = ', char(model.result.dataset('dset1').getString(pn))]);
    end
catch ME
    disp(['dset1 inspect error: ', ME.message]);
end
exit;