addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end
m_ok = mphload('C:\tmp\Regenerator14_yunnan_cone_solved.mph');
disp('=== Working model ht features selections ===');
feats = m_ok.physics('ht').feature.tags;
for i=1:length(feats)
    ft = char(feats(i));
    try
        ent = m_ok.physics('ht').feature(ft).selection.entities;
        disp(['ht feature: ', ft, ' entities: [', num2str(ent'), ']']);
    catch ME
        disp(['ht feature: ', ft, ' ERROR: ', ME.message]);
    end
end
exit;