addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end
m_bad = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified.mph');
phys = {'tds', 'tds2', 'ht'};
for p=1:length(phys)
    pn = phys{p};
    disp(['=== Physics: ', pn, ' ===']);
    feats = m_bad.physics(pn).feature.tags;
    for i=1:length(feats)
        ft = char(feats(i));
        try
            ent = m_bad.physics(pn).feature(ft).selection.entities;
            disp([pn, ' feature: ', ft, ' entities: [', num2str(ent'), ']']);
        catch ME
            disp([pn, ' feature: ', ft, ' ERROR: ', ME.message]);
        end
    end
end
exit;