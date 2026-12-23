function set_operating_and_fault_conditions(model, dcsParams, faultParams)
% SET_OPERATING_AND_FAULT_CONDITIONS Configures DCS operating boundaries,
% height-dependent conical mass-conserving solid velocity, Johnson screen
% local clogging (both inner screen resistance & gas flow diversion), and
% catalyst radial maldistribution (skewed solid flow).

if nargin < 2 || isempty(dcsParams)
    dcsParams = struct();
end
if nargin < 3 || isempty(faultParams)
    faultParams = struct();
end

% 1. Apply DCS Operating Parameters with defaults
set_default_param(model, dcsParams, 'M_cat',      '1100[kg/h]');
set_default_param(model, dcsParams, 'Q_gas_std',  '18000[m^3/h]');
set_default_param(model, dcsParams, 'T_gas_in1',  '476.9[degC]');
set_default_param(model, dcsParams, 'y_O2_in1',   '0.0067');
set_default_param(model, dcsParams, 'T_solid_in', '440[degC]');
set_default_param(model, dcsParams, 'w_coke_in',  '0.038');
set_default_param(model, dcsParams, 'P_abs',      '0.35[MPa]');

% 2. Apply Fault Parameters (Johnson Screen Clogging & Catalyst Maldistribution)
beta_clog  = get_field_or_default(faultParams, 'beta_clog',  0.0);
z_clog     = get_field_or_default(faultParams, 'z_clog',     2.60);
L_clog     = get_field_or_default(faultParams, 'L_clog',     1.30);
dr_clog    = get_field_or_default(faultParams, 'dr_clog',    0.15);
alpha_skew = get_field_or_default(faultParams, 'alpha_skew', 0.0);

model.param.set('beta_clog',  sprintf('%.4f', beta_clog),  '约翰逊网局部堵塞比例 (0~0.99)');
model.param.set('z_clog',     sprintf('%.4f[m]', z_clog),  '筛网堵塞中心高度');
model.param.set('L_clog',     sprintf('%.4f[m]', L_clog),  '筛网堵塞区轴向长度');
model.param.set('dr_clog',    sprintf('%.4f[m]', dr_clog), '筛网堵塞近壁影响厚度');
model.param.set('alpha_skew', sprintf('%.4f', alpha_skew), '催化剂径向偏流系数 (0为均匀)');

% 3. Configure Conical Mass-Conserving & Radial-Skewed Solid Velocity in var1
v1 = model.variable('var1');
v1.set('R_in_local',    'R_in_bot + (R_in_top - R_in_bot)*(z/H_bed)');
v1.set('A_cross_local', 'pi*(R_out^2 - R_in_local^2)');
% Area-normalized radial coordinate eta_area in [0, 1] so integral over annulus = 1.0
v1.set('eta_area',      '(r^2 - R_in_local^2) / (R_out^2 - R_in_local^2)');
v1.set('f_skew_r',      '1 + alpha_skew * (2*eta_area - 1)');
v1.set('u_solid_z',     '-(M_cat / (rho_b * A_cross_local)) * f_skew_r');

model.physics('tds2').feature('cdm1').set('u', {'0', '0', 'u_solid_z'});

% 4. Configure Johnson Screen Local Clogging (Inner Screen Resistance + Gas Flow Diversion)
v1.set('mask_clog_z', 'flc2hs(z - (z_clog - L_clog/2), 0.12[m]) * flc2hs((z_clog + L_clog/2) - z, 0.12[m])');
v1.set('mask_clog_r', 'flc2hs((R_in_local + dr_clog) - r, 0.04[m])');
v1.set('f_perm_clog', 'max(0.01, 1 - beta_clog * mask_clog_z * mask_clog_r)');

% Gas flow diversion along outer screen (conserving total gas flow Q_gas_std)
v1.set('U_in_local',  'Velocity_Inward * (1 - 0.65*beta_clog*mask_clog_z) / (1 - 0.65*beta_clog*(L_clog/H_bed))');
model.physics('dl').feature('inl1').set('U0', 'U_in_local');

% Bind effective permeability kappa = 1.67e-9 * f_perm_clog to Porous Material pmat2
model.material('pmat2').propertyGroup('def').set('permeability', {'1.67e-9 * f_perm_clog'});

fprintf('[CONDITIONS] Configured operating & fault conditions: beta_clog=%.2f (z=%.2fm, L=%.2fm), alpha_skew=%.2f\n', ...
    beta_clog, z_clog, L_clog, alpha_skew);
end

function set_default_param(model, s, fname, defVal)
if isfield(s, fname) && ~isempty(s.(fname))
    model.param.set(fname, s.(fname));
else
    model.param.set(fname, defVal);
end
end

function val = get_field_or_default(s, fname, defVal)
if isfield(s, fname) && ~isempty(s.(fname))
    val = s.(fname);
else
    val = defVal;
end
end
