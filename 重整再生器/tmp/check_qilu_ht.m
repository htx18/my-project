addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end
m_qilu = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14.mph');
disp('=== Original Qilu Regenerator14.mph ht features selections ===');
feats = m_qilu.physics('ht').feature.tags;
for i=1:length(feats)
    ft = char(feats(i));
    try
        ent = m_qilu.physics('ht').feature(ft).selection.entities;
        disp(['ht feature: ', ft, ' entities: [', num2str(ent'), ']']);
    catch ME
        disp(['ht feature: ', ft, ' ERROR: ', ME.message]);
    end
end
exit;