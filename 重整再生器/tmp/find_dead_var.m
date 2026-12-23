addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end
m_bad = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified.mph');
disp('Checking dl features on bad model...');
feats = m_bad.physics('dl').feature.tags;
for i=1:length(feats)
    ft = char(feats(i));
    try
        ent = m_bad.physics('dl').feature(ft).selection.entities;
        disp(['dl feature: ', ft, ' entities: [', num2str(ent'), ']']);
    catch ME
        disp(['dl feature: ', ft, ' ERROR: ', ME.message]);
    end
end
exit;