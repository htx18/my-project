addpath('D:\COMSOL60\Multiphysics\mli');
try mphstart('localhost', 2036); catch; end

m_ok = mphload('C:\tmp\Regenerator14_yunnan_cone_solved.mph');
info = mphsolinfo(m_ok);
disp('OK Model Sol Info:');
disp(info);
disp('Datasets in OK model:');
dsets = m_ok.result.dataset.tags;
for i = 1:length(dsets)
    disp([dsets{i}, ' -> ', char(m_ok.result.dataset(dsets{i}).getType)]);
end

m_bad = mphload('d:\资料-重整\学习资料\重整再生器\tmp\Regenerator14_yunnan_cone_verified.mph');
info_bad = mphsolinfo(m_bad);
disp('FAIL Model Sol Info:');
disp(info_bad);
disp('Datasets in FAIL model:');
dsets_bad = m_bad.result.dataset.tags;
for i = 1:length(dsets_bad)
    disp([dsets_bad{i}, ' -> ', char(m_bad.result.dataset(dsets_bad{i}).getType)]);
end
exit;
