%% =====================================================================
%  verify_saved_model.m
%  Independent acceptance check of the delivered yunnan_cone_solved.mph:
%  reloads the archived model in a fresh server session, re-evaluates the
%  5 physical gates from the stored solution and prints the material /
%  flow properties actually used by the rebuilt model.
%  Writes verify_report.txt.
%% =====================================================================
import com.comsol.model.*
import com.comsol.model.util.*

addpath('D:\COMSOL60\Multiphysics\mli');
thisDir = fileparts(mfilename('fullpath'));
srv = 'D:\COMSOL60\Multiphysics\bin\win64\comsolmphserver.exe';
killCmd  = ['powershell -NoProfile -Command "Stop-Process -Name ''*comsolmphserver*'' ' ...
            '-Force -ErrorAction SilentlyContinue"'];
startCmd = sprintf(['powershell -NoProfile -Command "if (-not (Get-NetTCPConnection ' ...
                    '-LocalPort 2036 -ErrorAction SilentlyContinue)) { Start-Process ' ...
                    '-FilePath ''%s'' -ArgumentList ''-port 2036 -silent'' -WindowStyle Hidden }"'], srv);
model = []; ok = false;
for attempt = 1:4
    if attempt > 1, system(killCmd); pause(2); end
    system(startCmd); pause(3);
    try
        mphstart(2036);
        model = mphload('yunnan_cone_solved.mph');
        ok = true; break;
    catch err
        fprintf('attempt %d failed: %s\n', attempt, err.message);
    end
end
if ~ok, error('cannot load yunnan_cone_solved.mph'); end

outFile = fullfile(thisDir, 'verify_report.txt');
if exist(outFile,'file'), delete(outFile); end
diary(outFile); diary on;

fprintf('===== INDEPENDENT ACCEPTANCE CHECK OF yunnan_cone_solved.mph =====\n');
fprintf('time: %s\n', datestr(now));

%% geometry / mesh / solution integrity
g = model.geom('geom1');
fprintf('\n[geometry]\n');
fprintf('  domains = %d, boundaries = %d\n', g.getNDomains, g.getNBoundaries);
for b = 1:g.getNBoundaries
    c = mphgetcoords(model,'geom1','boundary',b);
    fprintf('  bnd %d : r[%.3f,%.3f]  z[%.3f,%.3f]  L=%.3f\n', b, ...
        min(c(1,:)),max(c(1,:)),min(c(2,:)),max(c(2,:)), ...
        sum(sqrt(diff(c(1,:)).^2+diff(c(2,:)).^2)));
end
fprintf('  polygon vertices: %s\n', mat2str(round([0.75 0; 1.25 0; 1.25 4.84; 1.00 4.84],3)));

fprintf('\n[mesh / solution]\n');
fprintf('  nElem        = %d\n', model.mesh('mesh1').getNumElem);
dofs = 0; try, dofs = length(model.sol('sol1').getU); catch, end
fprintf('  DOF (getU)   = %d\n', dofs);
fprintf('  plot groups remaining = %d\n', length(model.result.tags));
fprintf('  active physics: %s\n', char(join(string(model.physics.tags), ', ')));

% material domain bindings
fprintf('\n[material bindings]\n');
for mt = {'mat1','pmat2'}
    m = model.material(mt{1});
    fprintf('  %-6s %-22s sel(2D) = [%s]\n', mt{1}, char(m.label), num2str(m.selection.entities(m.selection.dimension)'));
end

%% field re-evaluation
E = struct();
exprs = {'ht.porous.pm.T','ht.porous.fluid.T','mass_frac_C','c_O2','p','u_solid_z'};
names = {'Ts','Tf','coke','cO2','p','uz'};
for i = 1:numel(exprs)
    d = mpheval(model, exprs{i}, 'edim', 2);
    E.(names{i}) = d;
end
nNodes = numel(E.Ts.d1);
fprintf('\n[field ranges over %d nodes]\n', nNodes);
fprintf('  Ts   : %.2f .. %.2f degC\n', min(E.Ts.d1)-273.15, max(E.Ts.d1)-273.15);
fprintf('  Tf   : %.2f .. %.2f degC\n', min(E.Tf.d1)-273.15, max(E.Tf.d1)-273.15);
fprintf('  coke : %.5f .. %.5f wt%%\n', 100*min(E.coke.d1), 100*max(E.coke.d1));
fprintf('  c_O2 : %.5f .. %.5f mol/m3\n', min(E.cO2.d1), max(E.cO2.d1));
fprintf('  p    : %.2f .. %.2f Pa\n', min(E.p.d1), max(E.p.d1));
fprintf('  |uz| : %.5f .. %.5f mm/s\n', 1e3*min(abs(E.uz.d1)), 1e3*max(abs(E.uz.d1)));

%% material / flow properties actually used
fprintf('\n[effective material / flow properties]\n');
cand = {'dl.mu','dl.rho','dl.pA','dl.kappa','dl.epsilon','dl.porous1.kappa','dl.porous1.epsilon', ...
        'ht.porous.pm.epsilon','ht.porous1.rho_s','ht.k_s','ht.porous.pm.k_s','ht.porous.pm.Cp_s'};
for i = 1:numel(cand)
    try
        d = mpheval(model, cand{i}, 'edim', 2);
        fprintf('  %-24s = %.6g .. %.6g\n', cand{i}, min(d.d1), max(d.d1));
    catch err
        fprintf('  %-24s <not exposed by LiveLink>\n', cand{i});
    end
end

%% five gates recomputed
fprintf('\n[gate re-computation]\n');
bGasOut = 1; bCatOut = 2; bCatIn = 3; bGasIn = 4;
A_top = pi*(1.25^2-1.00^2); A_bot = pi*(1.25^2-0.75^2);
uTop = mean(abs(mpheval(model,'u_solid_z','selection',bCatIn,'edim',1).d1));
uBot = mean(abs(mpheval(model,'u_solid_z','selection',bCatOut,'edim',1).d1));
TsIn  = mean(mpheval(model,'ht.porous.pm.T','selection',bCatIn,'edim',1).d1)-273.15;
cokeOut = 100*mean(mpheval(model,'mass_frac_C','selection',bCatOut,'edim',1).d1);
pInB  = mean(mpheval(model,'p','selection',bGasIn,'edim',1).d1);
pOutB = mean(mpheval(model,'p','selection',bGasOut,'edim',1).d1);
dPtot = max(E.p.d1)-min(E.p.d1);
fprintf('  G1 nElem=%d DOF=%d finite=%d\n', model.mesh('mesh1').getNumElem, dofs, ...
        all(isfinite(E.Ts.d1))&&all(isfinite(E.Tf.d1))&&all(isfinite(E.p.d1)));
fprintf('  G2 |uz_top|=%.4f mm/s  |uz_bot|=%.4f mm/s  ratio=%.4f (theory %.4f = A_bot/A_top)\n', ...
        1e3*uTop, 1e3*uBot, uTop/uBot, A_bot/A_top);
fprintf('  G3 Ts_in=%.2f degC  Ts_max=%.2f degC  Tf_max=%.2f degC\n', TsIn, max(E.Ts.d1)-273.15, max(E.Tf.d1)-273.15);
fprintf('  G4 coke_out=%.4f wt%%  c_O2 in=%.4f out(mean)=%.4f mol/m3\n', cokeOut, ...
        max(E.cO2.d1), mean(mpheval(model,'c_O2','selection',bGasOut,'edim',1).d1));
fprintf('  G5 p_in(mean)=%.1f Pa p_max=%.1f Pa p_out=%.1f Pa dP_total=%.1f Pa\n', pInB, max(E.p.d1), pOutB, dPtot);

fprintf('\nVERDICT: %s\n', ternaryStr( ...
    (dofs>10000) && (abs(uTop/uBot-A_bot/A_top)<5e-3) && (max(E.Ts.d1)-273.15>505) && ...
    (max(E.Ts.d1)-273.15<515) && (cokeOut<0.10) && (dPtot>=780) && (dPtot<=860), ...
    'ALL FIVE GATES PASS', 'SOME GATE NOT SATISFIED'));

diary off;
fprintf('DONE verify\n');
exit;

function s = ternaryStr(c, a, b)
    if c, s = a; else, s = b; end
end
