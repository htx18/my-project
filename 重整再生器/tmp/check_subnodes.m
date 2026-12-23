addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end
m_ok = mphload('C:\tmp\Regenerator14_yunnan_cone_solved.mph');
disp('=== m_ok porous1 subnodes ===');
try
    sub_tags = m_ok.physics('ht').feature('porous1').feature.tags;
    for k=1:length(sub_tags)
        sft = char(sub_tags(k));
        disp(['Subnode: ', sft, ' Type: ', char(m_ok.physics('ht').feature('porous1').feature(sft).getType)]);
    end
catch ME
    disp(['Subnode inspect error: ', ME.message]);
end
exit;