addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end

m = mphload('d:\资料-重整\学习资料\重整再生器\tmp\step3_final_cone_verified.mph');
disp('Mesh elements:');
mstats = mphmeshstats(m);
disp(['  Total elements: ', num2str(mstats.numel)]);
disp(['  Element types: ', strjoin(string(mstats.types), ', ')]);
disp(['  Mesh domains: ', num2str(mstats.elementtypes)]);

disp('Sol1 Variables detail:');
v1 = m.sol('sol1').feature('v1');
vtags = string(v1.feature.tags);
for i = 1:length(vtags)
    vt = char(vtags(i));
    try
        ent = v1.feature(vt).selection.entities;
        disp(['  Variable: ', vt, ' -> entities: [', num2str(ent'), ']']);
    catch
        disp(['  Variable: ', vt, ' -> no selection.entities']);
    end
end

exit;
