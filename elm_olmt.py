#!/usr/bin/env python
import re, sys
from OLMTutils import (
    get_machine_info,
    get_site_info,
    get_point_list,
    get_default_diag_vars,
    pathfinder_compute_node_error,
)
import os, glob
import numpy as np
import configparser
import argparse
import importlib.util
import subprocess
import shlex


def next_soil_heating_history_tape(postproc_vars, sitegroup):
    """Return the first unused zero-based history-tape number.

    ELM always writes the default h0 tape.  OLMT then adds one tape for each
    nonempty postprocessing group (gridded and indexed).  Peatland gridded
    diagnostics are also copied to the indexed tape so that topounit output is
    retained.  The hourly heating-control stream must immediately follow those
    tapes: ELM aborts if a configured tape between them is empty.
    """
    variables = list(postproc_vars or [])
    has_gridded = any('_pft' not in value and '_col' not in value
                      for value in variables)
    has_indexed = any('_pft' in value or '_col' in value
                      for value in variables)
    if str(sitegroup).strip().lower() == 'peatlands' and has_gridded:
        has_indexed = True
    return 1 + int(has_gridded) + int(has_indexed)


def _create_spruce_diagnostics_script(olmt_dir, run_root, case_prefix,
                                      diagnostics_dir, start_year, end_year,
                                      profile_start_year=None,
                                      profile_end_year=None,
                                      smoke_test=False,
                                      soil_temperature_observations=None,
                                      soil_temperature_model_start_year=None,
                                      soil_temperature_model_end_year=None,
                                      soil_temperature_observation_years=None):
    """Create the post-treatment standard diagnostics command script."""
    os.makedirs(diagnostics_dir, exist_ok=True)
    script = os.path.join(diagnostics_dir, 'run_spruce_full_diagnostics.sh')
    command = [
        sys.executable,
        os.path.join(olmt_dir, 'tools', 'run_spruce_full_diagnostics.py'),
        '--run-root', run_root,
        '--case-prefix', case_prefix,
        '--diagnostics-dir', diagnostics_dir,
    ]
    if start_year is not None:
        command += ['--start-year', str(start_year)]
    if end_year is not None:
        command += ['--end-year', str(end_year)]
    if profile_start_year is not None:
        command += ['--profile-start-year', str(profile_start_year)]
    if profile_end_year is not None:
        command += ['--profile-end-year', str(profile_end_year)]
    if smoke_test:
        command.append('--smoke-test')
    if soil_temperature_observations:
        command += [
            '--soil-temperature-observations', str(soil_temperature_observations),
            '--soil-temperature-model-start-year',
            str(soil_temperature_model_start_year),
            '--soil-temperature-model-end-year',
            str(soil_temperature_model_end_year),
            '--soil-temperature-observation-years',
            str(soil_temperature_observation_years),
        ]
    with open(script, 'w') as output:
        output.write('#!/bin/bash\nset -euo pipefail\n')
        output.write('cd '+shlex.quote(olmt_dir)+'\n')
        output.write(shlex.join(command)+'\n')
    os.chmod(script, 0o755)
    return script

def machine_path_defaults(machine, rootdir, inputdata, modelroot_name='E3SM'):
    """Return portable path defaults for the detected OLMT machine."""
    user = os.environ.get('USER', '')
    inputdata = inputdata.rstrip('/')
    modelroot_name = str(modelroot_name).strip() or 'E3SM'
    defaults = {
        'rootdir': rootdir,
        'inputdata': inputdata,
        'caseroot': os.path.join(rootdir, 'e3sm_cases'),
        'runroot': os.path.join(rootdir, 'e3sm_run'),
        'olmtdir': os.path.dirname(os.path.abspath(__file__)),
    }
    if machine == 'docker':
        defaults['modelroot'] = '/code/'+modelroot_name
    elif machine == 'pathfinder':
        defaults['modelroot'] = (
                '/projects/hpcl-cli185/proj-shared/'+user+'/'+modelroot_name)
    elif machine == 'linux-generic':
        defaults['modelroot'] = os.path.join(
                os.environ.get('HOME', ''), 'models', modelroot_name)
    else:
        defaults['modelroot'] = ''
    return defaults

def apply_machine_defaults(cfg):
    """Fill missing [machine] paths before resolving cross-section placeholders."""
    machine_cfg = cfg.setdefault('machine', {})
    machine_name = machine_cfg.get('machine_name', '')
    modelroot_name = machine_cfg.get('modelroot_name', 'E3SM')
    machine, rootdir, inputdata, queue, project, hostname, apptainer_bind = \
        get_machine_info(machine_name=machine_name)
    for key, value in machine_path_defaults(
            machine, rootdir, inputdata, modelroot_name=modelroot_name).items():
        if key not in machine_cfg or machine_cfg[key] == '':
            machine_cfg[key] = value
    return cfg

def load_config(config_file):
    """Load configuration from file and return as dictionary"""
    config = configparser.ConfigParser(interpolation=configparser.ExtendedInterpolation())
    config.optionxform = str  # Preserve case of option names
    config.read(config_file)
    
    # Convert to nested dictionary for easier access
    cfg = {}
    for section in config.sections():
        cfg[section] = {}
        for key, value in config.items(section, raw=True):
            # Strip quotes from the value first
            value = value.strip().strip('\'"')
            # Expand environment variables (e.g. $USER, ${USER}) before configparser interpolation
            value = os.path.expandvars(value)
            # Skip conversion for specific keys
            if key == 'startdate_add_co2':
                cfg[section][key] = str(value)
                continue
            # Handle different data types
            if value.lower() in ['true', 'false']:
                cfg[section][key] = value.lower() == 'true'
            elif not ',' in value:
                # Handle single values
                if value.isdigit() or key in ['hist_nhtfrq', 'nhtfrq', 'hist_mfilt', 'mfilt']:
                    cfg[section][key] = int(value)
                elif value.replace('.', '').replace('-', '').isdigit():
                    cfg[section][key] = float(value)
                else:
                    if 'variables' in key:
                        cfg[section][key] = [value] 
                    else:
                        if value:
                            cfg[section][key] = value 
                        else:
                            cfg[section][key] = ''
            else:
                # Handle comma-separated lists
                items = [x.strip().strip('\'"') for x in value.split(',')]
                # Try to convert to numeric types
                try:
                    # Try int first
                    if key in ['hist_nhtfrq', 'nhtfrq', 'hist_mfilt', 'mfilt']:
                        # Store as comma-separated string for Fortran namelist
                        cfg[section][key] = ', '.join(str(int(x)) for x in items)
                    else:
                        cfg[section][key] = [int(x) for x in items]
                except ValueError:
                    try:
                        # Try float
                        cfg[section][key] = [float(x) for x in items]
                    except ValueError:
                        if 'variables' in key or 'sites' in key:
                            cfg[section][key] = [str(x) for x in items]
                        else:
                            # Keep as comma-separated string for string lists (except sites)
                            if 'hist_fincl' in key:
                                # Special handling for hist_fincl to keep quotes
                                items = [f"'{x}'" for x in items]
                            cfg[section][key] = ', '.join(items)

    cfg = apply_machine_defaults(cfg)
    cfg = resolve_placeholders(cfg)
    return cfg


def resolve_placeholders(cfg):
    """Resolve %(variable)s placeholders in the configuration dictionary."""
    placeholder_pattern = re.compile(r"%\(([^)]+)\)s")
    
    for section, options in cfg.items():
        for key, value in options.items():
            if isinstance(value, str):
                # Replace placeholders in the string
                matches = placeholder_pattern.findall(value)
                for match in matches:
                    # Look for the variable in all sections
                    replacement = None
                    for sec, opts in cfg.items():
                        if match in opts:
                            replacement = opts[match]
                            break
                    if replacement is not None:
                        value = value.replace(f"%({match})s", str(replacement))
                cfg[section][key] = value
    return cfg

def process_treatment_options(cfg):
    """Process treatment options and create lists for each treatment."""
    treatments = []
    treatment_data = {}

    # Extract global options from the [treatment_options] section
    global_options = cfg.get('treatment_options', {})

    # Iterate through all sections to find treatment-specific options
    for section in cfg:
        # Skip the [treatment_options] section
        if section == 'treatment_options':
            continue

        # Process sections that start with "treatment"
        if section.startswith('treatment'):
            treatment_name = cfg[section].get('name', f"Unnamed_{section}")
            treatments.append(treatment_name)
            treatment_data[treatment_name] = global_options.copy()  # Start with global options

            # Add case-specific options from the current treatment section
            for key, value in cfg[section].items():
                treatment_data[treatment_name][key] = value
    return treatments, treatment_data

def main():
    parser = argparse.ArgumentParser(description='Run ELM BGC simulations')
    parser.add_argument('--config', '-c', default='run_config.cfg',
                       help='Configuration file (default: run_config.cfg)')
    parser.add_argument('--gui', action='store_true', help='Launch GUI to create configuration')
    args = parser.parse_args()

    print('\n')
    print(f"    *** OLMT ***")
    if args.gui:
        subprocess.run([sys.executable, 'GUI_experimental.py'])
        print('GUI launched. Exiting.')
        return

    # Load configuration
    cfg = load_config(args.config)
    print(f"Loaded configuration from {args.config}")
    
    # Get machine info
    machine_name = cfg['machine'].get('machine_name', '')
    machine, rootdir, inputdata, queue, project, hostname, apptainer_bind = \
        get_machine_info(machine_name=machine_name)
    try:
        pathfinder_compute_node_error(machine, configured_machine_name=machine_name)
    except RuntimeError as err:
        print('ERROR: '+str(err), file=sys.stderr)
        sys.exit(1)
    print('Machine: '+machine+'\n')
    
    # Override machine defaults with config values if provided
    queue = cfg['machine'].get('queue', queue)
    partition = cfg['machine'].get('partition', '')
    project = cfg['machine'].get('project', project)
    inputdata = cfg['machine'].get('inputdata', inputdata)
    caseroot = cfg['machine'].get('caseroot', rootdir + '/e3sm_cases')
    runroot = cfg['machine'].get('runroot', rootdir + '/e3sm_run')
    modelroot = cfg['machine'].get('modelroot',
            machine_path_defaults(machine, rootdir, inputdata,
                modelroot_name=cfg['machine'].get('modelroot_name', 'E3SM'))['modelroot'])
    exeroot = cfg['machine'].get('exeroot', '')
    debug = cfg['machine'].get('debug', False)
    walltime = cfg['machine'].get('walltime', 24)
    apptainer = cfg['machine'].get('apptainer', '')
    print('Run root directory:  '+runroot)
    print('Case root directory: '+caseroot)
    print('Input data directory: '+inputdata)
    print('Model root directory: '+modelroot+'\n')

    # Extract configuration values
    runtype = cfg['simulation']['runtype']
    mettype = cfg['simulation']['mettype']
    metdir = cfg['simulation'].get('metdir', '')
    case_suffix = cfg['simulation'].get('case_suffix', '')
    case_prefix = cfg['simulation'].get('case_prefix', '')
    custom_compset = cfg['simulation'].get('compset', '')
    tstep = cfg['simulation'].get('tstep', 1)
    emulator_enabled = cfg['simulation'].get('emulator', False)
    setup_only = cfg['simulation'].get('setup_only', False)
    treatment_only = cfg['simulation'].get('treatment_only', False)
    treatment_startyear = cfg['simulation'].get('treatment_startyear', None)

    # Site configuration
    if runtype == 'site':
        sites = cfg['simulation']['sites']
        if isinstance(sites, str):
            sites = [sites]
        sitegroup = cfg['simulation']['sitegroup']
        numproc = 1
        lat_bounds = [-180,180]
        lon_bounds = [-90, 90]
    else:
        sites = ['']
        sitegroup=''
        region_name = cfg['simulation'].get('name','global')
        numproc = cfg['simulation']['numproc']
        if runtype == 'latlon_list':
            point_list_file = cfg['simulation']['point_list_file']
        lat_bounds = cfg['simulation']['lat_bounds']
        lon_bounds = cfg['simulation']['lon_bounds']
    use_cpl_bypass = cfg['simulation'].get('use_cpl_bypass',True)
    res = cfg['simulation']['res']
    # Option to build the offline driver alongside the regular executable
    offline_driver = cfg['simulation'].get('offline_driver', False)
    # Pathfinder and Docker default to MCT; set cime_driver explicitly to override.
    cime_driver = cfg['simulation'].get('cime_driver', '')
    
    # Biogeochemistry options
    nutrients = cfg['biogeochemistry']['nutrients']
    # Preserve OLMT's historical CN accelerated spinup for CNP workflows,
    # while allowing calibrated CNP cases to carry P through that phase.
    ad_spinup_nutrients = cfg['biogeochemistry'].get(
        'ad_spinup_nutrients', 'CN' if nutrients == 'CNP' else nutrients)
    if ad_spinup_nutrients not in ('CN', 'CNP') and nutrients in ('CN', 'CNP'):
        raise ValueError('ad_spinup_nutrients must be CN or CNP for CN/CNP runs')
    if nutrients == 'CN' and ad_spinup_nutrients == 'CNP':
        raise ValueError('ad_spinup_nutrients cannot be CNP when final nutrients is CN')
    nutrient_comp = cfg['biogeochemistry'].get('nutrient_comp','')
    soil_decomp = cfg['biogeochemistry'].get('soil_decomp','')
    plant_hydraulics = str(cfg['biogeochemistry'].get(
        'plant_hydraulics', False)).strip().lower() in (
            'true', '.true.', '1', 'yes', 'on')
    print(f"Running {runtype} simulation with {nutrients} nutrients")
    #print('\n')
    
    # FATES options
    use_fates = cfg['biogeochemistry'].get('use_fates', False)
    if use_fates:
        if 'fates_pft' not in cfg['biogeochemistry']:
            raise ValueError("FATES PFT configuration missing in the config file.")
        else:
            fates_pft = cfg['biogeochemistry']['fates_pft']
        pft_duplicates = cfg['biogeochemistry'].get('pft_duplicates', 1)
    # Crop options
    use_crop = cfg['biogeochemistry'].get('use_crop', False)

    # Run lengths
    nyears_ad = cfg['run_lengths'].get('nyears_ad', 0)
    nyears_final = cfg['run_lengths'].get('nyears_final', 0)
    if (nutrients == 'none'):
        nyears_final = cfg['run_lengths'].get('nyears', nyears_final)
    nyears_trans = cfg['run_lengths'].get('nyears_trans', 0)
    run_startyear = cfg['run_lengths'].get('trans_startyear', 1850)
    if (nutrients == 'none'):
        run_startyear = cfg['run_lengths'].get('startyear', run_startyear)
    resubmit_years = cfg['run_lengths'].get('resubmit_years', 0)
    force_full_spinup_cycles = cfg['run_lengths'].get('force_full_spinup_cycles', True)
    stop_option = cfg['run_lengths'].get('stop_option', 'nyears')
    stop_n = cfg['run_lengths'].get('stop_n', None)
    rest_option = cfg['run_lengths'].get('rest_option', stop_option)
    rest_n = cfg['run_lengths'].get('rest_n', stop_n)

    # Ensemble options
    ensemble_resubmit_years = resubmit_years
    ensemble_restart_option = 'end'
    ensemble_restart_n = 1
    surrogate_exclude_zeros = False
    surrogate_zero_threshold = 0.0
    if ('ensemble' in cfg):
        parm_list = cfg['ensemble'].get('parm_list', '')
        ensemble_multitreatment = cfg['ensemble'].get('multi_treatment', False)
        surrogate_exclude_zeros = cfg['ensemble'].get('exclude_zero_productivity', False)
        surrogate_zero_threshold = cfg['ensemble'].get('zero_productivity_threshold', 0.0)
        if (parm_list != ''):
            nsamples = cfg['ensemble']['nsamples']
            np_ensemble = cfg['ensemble'].get('np_ensemble',nsamples)
            ensemble_file = cfg['ensemble'].get('ensemble_file','')
            finidat_root = cfg['ensemble'].get('finidat_root', '')
            ensemble_resubmit_years = cfg['ensemble'].get('resubmit_years', resubmit_years)
            ensemble_restart_option = cfg['ensemble'].get('restart_option', 'end')
            ensemble_restart_n = cfg['ensemble'].get('restart_n', 1)
    else:
        parm_list = ''
        ensemble_resubmit_years = resubmit_years
        ensemble_multitreatment = False

    # Calibration options.  ``auto`` preserves the historical single-case
    # behavior; ``multitreatment`` trains each treatment independently and
    # runs one joint calibration from the final treatment case.
    calibration_mode = 'auto'
    calibration_variables = []
    calibration_mcmc_steps = 10000
    calibration_nwalkers = 0
    calibration_fit_error = True
    calibration_run_gsa = True
    calibration_parameter_constraints = None
    if 'calibration' in cfg:
        calibration_mode = str(cfg['calibration'].get('mode', 'auto')).strip().lower()
        calibration_variables = cfg['calibration'].get('variables', [])
        if isinstance(calibration_variables, str):
            calibration_variables = [calibration_variables]
        calibration_mcmc_steps = int(cfg['calibration'].get('mcmc_steps', 10000))
        calibration_nwalkers = int(cfg['calibration'].get('nwalkers', 0))
        calibration_fit_error = bool(cfg['calibration'].get('fit_error', True))
        calibration_run_gsa = bool(cfg['calibration'].get('run_gsa', True))
        calibration_parameter_constraints = cfg['calibration'].get(
            'ordered_parameter_constraints', None)
        valid_calibration_modes = ['auto', 'single', 'multisite', 'multitreatment',
                                   'none', 'off']
        if calibration_mode not in valid_calibration_modes:
            raise ValueError(
                'Unknown [calibration] mode '+calibration_mode+'; expected one of '+
                ', '.join(valid_calibration_modes))
        if calibration_mcmc_steps < 0:
            raise ValueError('[calibration] mcmc_steps must be nonnegative')
        if calibration_nwalkers < 0:
            raise ValueError('[calibration] nwalkers must be nonnegative')

    # Load case options and treatment options from config file
    case_options = {}
    treatment_options = {}
   
    if 'case_options' in cfg:
        case_options = cfg['case_options'].copy()
        #print('Case options:')
        #for key, value in case_options.items():
        #    print(f"  {key}: {value}")  
    if runtype == 'site' and str(sitegroup).strip().lower() == 'fluxnet_shuttle_peatlands':
        case_options.setdefault('use_humhol', '.true.')
    
    if 'parameters' in cfg:
        all_parameters = cfg['parameters'].copy()
        # Split parameters into ELM and FATES based on prefix
        add_parameter = {}
        add_fates_parameter = {}
        for key, value in all_parameters.items():
            if key.startswith('fates_'):
                add_fates_parameter[key] = value
            else:
                add_parameter[key] = value
 
    if 'surface_data' in cfg:
        add_surfdata = cfg['surface_data'].copy()

    if 'treatment_options' in cfg:
        treatments, treatment_options = process_treatment_options(cfg)
    else:
        treatments = []
    spruce_diagnostics = cfg.get('spruce_diagnostics', {})
    auto_spruce_diagnostics = bool(spruce_diagnostics.get('enabled', False))
    if calibration_mode == 'multitreatment':
        if not ensemble_multitreatment:
            raise ValueError(
                '[calibration] mode=multitreatment requires '
                '[ensemble] multi_treatment=True')
        if len(treatments) < 2:
            raise ValueError(
                '[calibration] mode=multitreatment requires at least two treatment cases')

     # Post-processing
    postproc_vars = []
    if ('postprocessing' in cfg):
        # Set default postproc years based on whether treatments exist
        # Default to transition period or run period
        def_postproc_startyear = run_startyear
        def_postproc_endyear = run_startyear + nyears_trans - 1 
        # If treatment cases exist
        if treatments:
            # Default to treatment period
            def_postproc_startyear = run_startyear + nyears_trans
            def_postproc_endyear = run_startyear + nyears_trans + max([treatment_options[t]['nyears'] for t in treatments]) - 1
        postproc_vars = cfg['postprocessing'].get('variables', get_default_diag_vars(nutrients, use_fates))
        if postproc_vars is False:
            # ConfigObj parses ``variables = false`` as a boolean. Treat it as
            # an empty output request for spinup-only ensemble runs.
            postproc_vars = []
        postproc_startyear = cfg['postprocessing'].get('startyear', def_postproc_startyear)
        postproc_endyear = cfg['postprocessing'].get('endyear', def_postproc_endyear)
        postproc_freq = cfg['postprocessing'].get('frequency', 'monthly')
        postproc_pfts = cfg['postprocessing'].get('pfts', [0])
        postproc_cols = cfg['postprocessing'].get('cols', [0])
        postproc_topounit = cfg['postprocessing'].get('topounit', -1)
        postproc_timeaverage = cfg['postprocessing'].get('timeaverage', 1)
        sens_plot_ntimesteps = cfg['postprocessing'].get('sens_plot_ntimesteps', None)

   # Observations 
    has_obs = False
    if ('observations' in cfg):
        obs_dir = cfg['observations']['location']
        obs_vars = cfg['observations']['variables']
        # Ensure obs_vars is always a list
        if isinstance(obs_vars, str):
            obs_vars = [obs_vars]
        elif not isinstance(obs_vars, list):
            obs_vars = list(obs_vars)
        obs_startyear = cfg['observations'].get('startyear', postproc_startyear)
        obs_endyear   = cfg['observations'].get('endyear', postproc_endyear)
        valid_months = cfg['observations'].get('months', list(range(1,13)))
        obs_format = cfg['observations'].get('format', 'fluxnet')
        obs_error_fraction = cfg['observations'].get('error_fraction', 0.15)
        obs_error_floor = cfg['observations'].get('error_floor', 1.0)
        has_obs = True


    if not emulator_enabled:
        # Remove specific file types from temp directory
        temp_dir = 'temp'
        for pattern in ['*.nc', '*.tmp']:
            files_to_remove = glob.glob(os.path.join(temp_dir, pattern))
            for file_path in files_to_remove:
                try:
                    os.remove(file_path)
                except OSError as e:
                    print(f"Warning: Could not remove {file_path}: {e}")

    if (runtype == 'site'):
        # Check to see if all reqested sites exist
        if not isinstance(sites,list):
            sites=[sites]

    if (sites[0] != ''):
        site_npfts = case_options.get('site_npfts', case_options.get('maxpatch_pft', None))
        siteinfo = get_site_info(inputdata, sitegroup=sitegroup, npfts=site_npfts)
        if sites[0] == 'all':
            sites = list(siteinfo.keys())
            print('Running all sites in '+sitegroup+' site group:')
            print(sites)
        else:
            for s in sites:
                if not (s in siteinfo.keys()):
                    print(s+' not in '+sitegroup+' site group. Exiting.')
                    print('Available sites: ',siteinfo.keys())
                    sys.exit(1)
            print('Running site(s): ', sites)
        if 'site_pft_fractions' in case_options:
            spec = case_options['site_pft_fractions']
            if isinstance(spec, str):
                spec = [x.strip() for x in spec.split(',') if x.strip()]
            if len(spec) % 2 != 0:
                raise ValueError('site_pft_fractions must be pft,pct pairs')
            max_pft = max(int(spec[i]) for i in range(0, len(spec), 2))
            for s in sites:
                if max_pft >= len(siteinfo[s]['PCT_NAT_PFT']):
                    expanded = np.zeros(max_pft + 1, float)
                    expanded[:len(siteinfo[s]['PCT_NAT_PFT'])] = siteinfo[s]['PCT_NAT_PFT']
                    siteinfo[s]['PCT_NAT_PFT'] = expanded
                siteinfo[s]['PCT_NAT_PFT'][:] = 0.0
                for i in range(0, len(spec), 2):
                    siteinfo[s]['PCT_NAT_PFT'][int(spec[i])] = float(spec[i + 1])
        point_list  = []
        region_name = ''
    else:
        sites=['']
        if (runtype == 'latlon_list'):
            point_list = get_point_list(point_list_file)
            print('Running ', len(point_list), 'grid cells')
            print('Points in '+point_list_file)
            if (numproc > len(point_list)):
                numproc = len(point_list)
                print('Warning:  number of processors greater than number '\
                    ,'of grid cells. Setting numproc = ',numproc)
        else:
            point_list = []
            print('Running with lat/lon bounding box')
            print('Lat: ', lat_bounds)
            print('Lon: ', lon_bounds)

    #APW: looks duplicated below, commenting out here
    ##Construct the list of compsets and suppring information
    #compset_type="I"
    #if (use_cpl_bypass):
    #    compset_type='ICB'
    # Construct the list of compsets and supporting information
    twophase=False
    compset_base=nutrients+nutrient_comp+soil_decomp+'BC'
    if (use_fates):
        compset_base='ELMFATES'
    if (use_crop):
        compset_base='ELMCNCROP'
    compset_type="I"
    if (use_cpl_bypass):
        compset_type='ICB'
    elif ((mettype != 'site' or 'PR-LUQ' in sites) and nyears_trans != 0):
        twophase=True       # if using DATM and reanalysis, split into 2 cases

    #TODO - move construction of compset lists to a function (in OLMTinfo)
    compsets=[]
    suffix=[]
    startyear=[]
    nyears=[]
    if (custom_compset != ''):
        compsets.append(custom_compset)
        suffix.append('')
        startyear.append(run_startyear)
        custom_nyears = cfg['run_lengths'].get('nyears', nyears_final)
        if (custom_nyears == 0):
            custom_nyears = max(nyears_ad, nyears_final, nyears_trans, 1)
        nyears.append(custom_nyears)
        depends=[-1]
    elif (not use_fates and (nutrients == 'none' or nutrients =='SP')):
        compsets.append(compset_type+'ELMBC')
        suffix.append('')
        startyear.append(run_startyear)
        nyears.append(nyears_final)
        depends=[-1]
    else:
        if (nyears_ad > 0):
            ad_compset_base = ad_spinup_nutrients+nutrient_comp+soil_decomp+'BC'
            compsets.append(compset_type+'1850'+ad_compset_base)  # ad_spinup
            suffix.append('ad_spinup')
            startyear.append(1)
            nyears.append(nyears_ad)
        if (nyears_final > 0):
            compsets.append(compset_type+'1850'+compset_base)  #Final spinup
            suffix.append('')
            startyear.append(1)
            nyears.append(nyears_final)
        if (nyears_trans != 0):
            compsets.append(compset_type+'20TR'+compset_base)  #Transient
            suffix.append('')
            startyear.append(run_startyear)
            nyears.append(nyears_trans)
        depends = np.cumsum(np.ones([len(compsets)],int))-2
        if (twophase):                            #add the phase 2 compset and case info
            compsets.append(compset_type+'20TR'+compset_base)  #Transient phase 2
            nyears.append(nyears[-1])
            suffix.append('phase2')
            depends = np.append(depends, depends[-1]+1)
            startyear.append(run_startyear)
    if treatment_only:
        if not treatments:
            raise ValueError('treatment_only=True requires at least one treatment')
        if not compsets:
            raise ValueError('treatment_only=True still requires a compset template; '
                             'set nyears_trans=1 or provide a custom compset')
        treatment_compset = compsets[-1]
        compsets = []
        suffix = []
        startyear = []
        nyears = []
        depends = np.array([], dtype=int)

    istreatment=np.zeros([len(compsets)],int)
    ncases_pretreatment = len(compsets)

    ensemble=False
    if (parm_list != ''):
        ensemble=True

    # Add treatment cases
    for t in treatments:
        nyears.append(treatment_options[t]['nyears'])
        istreatment = np.append(istreatment, 1)
        depends = np.append(depends, -1 if treatment_only else ncases_pretreatment-1)
        compsets.append(treatment_compset if treatment_only else compsets[-1])
        suffix.append(treatment_options[t]['name'])
        if treatment_only:
            if treatment_startyear is None:
                raise ValueError('treatment_only=True requires treatment_startyear')
            startyear.append(int(treatment_startyear))
        else:
            startyear.append(startyear[ncases_pretreatment-1]+ nyears[ncases_pretreatment-1])

    # PHS is a build-namelist mode in ELM. Carry its compset marker through
    # every phase so ELMcase appends the required -hydrstress option while
    # preserving OLMT's ordinary multi-phase BGC case chain.
    if plant_hydraulics:
        compsets = [comp if 'PHS' in comp else comp+'PHS'
                    for comp in compsets]

    # Warmed treatments can use an untreated treatment as a runtime-generated
    # soil-temperature reference without changing the restart predecessor.
    # ``depends`` remains the scientific restart chain; ``job_depends`` adds
    # the scheduling edge that ensures the T0.00 post-run stream exists.
    job_depends = np.array(depends, copy=True)
    soil_heating_reference_name = cfg.get('treatment_options', {}).get(
        'soil_heating_reference_treatment', '')
    soil_heating_reference_index = -1
    if soil_heating_reference_name:
        for c in range(ncases_pretreatment, len(suffix)):
            if suffix[c] == soil_heating_reference_name:
                soil_heating_reference_index = c
                break
        if soil_heating_reference_index < 0:
            raise ValueError('soil_heating_reference_treatment not found: '+
                             str(soil_heating_reference_name))
        for c in range(ncases_pretreatment, len(suffix)):
            treatment = treatment_options[suffix[c]]
            enabled = str(treatment.get('use_deep_soil_heating', '')).lower()
            if enabled in ('.true.', 'true', '1', 'yes', 'on'):
                job_depends[c] = soil_heating_reference_index

    print('\nELM simulation info:')
    multisite_scripts=[]
    for c in range(0,len(compsets)):
        print('Compset '+str(c+1)+': '+compsets[c])
        print('   Simulation starting year: '+str(startyear[c]))
        if (nyears[c] > 0):
            print('   Nominal simulation length:        '+str(nyears[c]))
        multisite_scripts.append('')
        if (istreatment[c]):
            tname = suffix[c]
            print('   Treatment:                '+tname)
        print('\n')
    if (ensemble):
        print('Ensemble size:  '+str(nsamples))
        print('Parameter list: '+parm_list+'\n')
        if (ensemble_resubmit_years):
            print('Ensemble resubmit interval: '+str(ensemble_resubmit_years)+' years\n')
    elif len(sites) > 1 and resubmit_years:
        print('Multi-site resubmit interval: '+str(resubmit_years)+' years\n')

    if emulator_enabled:
        emulator_adapter_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            'model_ELM',
            'emulator.py',
        )
        emulator_adapter_spec = importlib.util.spec_from_file_location(
            'olmt_emulator_adapter',
            emulator_adapter_path,
        )
        if emulator_adapter_spec is None or emulator_adapter_spec.loader is None:
            raise ImportError('Could not load ELM emulator adapter: '+emulator_adapter_path)
        emulator_adapter = importlib.util.module_from_spec(emulator_adapter_spec)
        emulator_adapter_spec.loader.exec_module(emulator_adapter)

        emulator_adapter.run_emulator_cases(
            cfg=cfg,
            sites=sites,
            siteinfo=siteinfo if sites[0] != '' else {},
            point_list=point_list,
            runtype=runtype,
            region_name=region_name,
            mettype=mettype,
            metdir=metdir,
            use_cpl_bypass=use_cpl_bypass,
            inputdata=inputdata,
            runroot=runroot,
            caseroot=caseroot,
            modelroot=modelroot,
            compsets=compsets,
            suffix=suffix,
            case_suffix=case_suffix,
            startyear=startyear,
            nyears=nyears,
            depends=depends,
            istreatment=istreatment,
            treatment_options=treatment_options,
            case_options=case_options,
            lat_bounds=lat_bounds,
            lon_bounds=lon_bounds,
            scriptdir=os.getcwd(),
        )
        return

    import model_ELM

    shuttle_config = cfg.get('fluxnet_shuttle', {})
    shuttle_enabled = shuttle_config.get(
        'enabled', str(sitegroup).strip().lower() in
        ('fluxnet_shuttle', 'fluxnet_shuttle_peatlands'))
    shuttle_inputs = {}
    if shuttle_enabled:
        if runtype != 'site' or mettype != 'site' or not use_cpl_bypass:
            raise ValueError('[fluxnet_shuttle] requires site runs with mettype=site and use_cpl_bypass=True')
        if sites == [''] or 'all' in sites:
            raise ValueError('[fluxnet_shuttle] requires explicit site IDs')
        from tools.fluxnet_shuttle_to_olmt import MAX_GAP_HOURS, _sha256, cached_site, sync_site
        shuttle_root = shuttle_config.get('output_root', os.path.join(
            inputdata, 'atm', 'datm7', 'CLM1PT_data', 'fluxnet_shttle'))
        ch4_base_file = shuttle_config.get('ch4_base_file', None)
        max_gap_hours = int(shuttle_config.get('max_gap_hours', MAX_GAP_HOURS))
        for shuttle_site in sites:
            if os.environ.get('OLMT_SHUTTLE_PREPARED') == '1':
                result = cached_site(shuttle_site, shuttle_root,
                                     _sha256(ch4_base_file) if ch4_base_file else None,
                                     max_gap_hours)
            else:
                result = sync_site(shuttle_site, shuttle_root,
                                   height=shuttle_config.get('height', None),
                                   ch4_base_path=ch4_base_file,
                                   max_gap_hours=max_gap_hours)
            shuttle_inputs[shuttle_site] = result['directory']
            print('FLUXNET Shuttle '+shuttle_site+': '+
                  ('reusing ' if result['reused'] else 'saved ')+result['directory'])

    nsites = len(sites)
    jobnum = np.zeros(len(compsets),int)  #list of submitted job ids

    for site in sites:
      cases={}
      ncases = len(compsets)  #how many cases we are running
      scriptdir=os.getcwd()

      for c in range(0,ncases):
        mysuffix = '_'.join(filter(None,[suffix[c],case_suffix]))

        cases[c] = model_ELM.ELMcase(caseid=str(case_prefix),compset=compsets[c], site=site, \
            caseroot=caseroot,runroot=runroot,inputdata=inputdata,modelroot=modelroot, \
            machine=machine, exeroot=exeroot, suffix=mysuffix, queue=queue, partition=partition, project=project,  \
            res=res, tstep=tstep, nyears=nyears[c],startyear=startyear[c], region_name=region_name, \
            lat_bounds=lat_bounds, lon_bounds=lon_bounds, np=numproc, point_list=point_list, \
            olmtdir=scriptdir, walltime=walltime, apptainer=apptainer, apptainer_bind=apptainer_bind, \
            offline_driver=offline_driver, cime_driver=cime_driver,
            resubmit_years=resubmit_years, debug=debug, sitegroup=sitegroup)
        #Save the other site names in first site's cases (for use in multi-site calibration)
        if site == sites[-1]:
            cases[c].all_sites = [s for s in sites]

        # Create the case
        cases[c].create_case()
        cases[c].case_options={}
        if (site != ''):
            cases[c].siteinfo = siteinfo[site]

        # Get the namelist options for this case
        whole_list_case_options = ['peatlands_upland_pfts', 'peatlands_upland_pft_fractions',
                'site_pft_fractions']
        for key in case_options.keys():
            if isinstance(case_options[key], list) and key not in whole_list_case_options:
                cases[c].case_options[key] = case_options[key][c]
            else:
                cases[c].case_options[key] = case_options[key]

        # Add the treatment options (must be list format)
        cases[c].treatment_name = ''
        if (istreatment[c]):
            tname = suffix[c]
            cases[c].treatment_name = tname
            for key in treatment_options[tname].keys():
                cases[c].case_options[key] = treatment_options[tname][key]
        if soil_heating_reference_index >= 0:
            reference_columns = cfg.get('treatment_options', {}).get(
                'soil_heating_reference_columns', '1,2')
            if isinstance(reference_columns, list):
                reference_columns = ','.join(str(value) for value in reference_columns)
            requested_reference_tape = int(cfg.get('treatment_options', {}).get(
                'soil_heating_reference_history_tape', 3))
            reference_tape = next_soil_heating_history_tape(
                postproc_vars, sitegroup)
            if reference_tape != requested_reference_tape:
                print('Adjusting soil-heating reference history tape from h'+
                      str(requested_reference_tape)+' to h'+str(reference_tape)+
                      ' to avoid an empty intermediate ELM history tape')
            if c == soil_heating_reference_index:
                cases[c].make_soil_heating_reference = True
                cases[c].soil_heating_reference_columns = reference_columns
                cases[c].soil_heating_reference_history_tape = reference_tape
                # Preserve the ordinary daily tape and add a compact hourly
                # column tape containing only the controller-depth diagnostic.
                # History filenames are zero based (h0, h1, ...), while the
                # ELM namelist arrays are one based. Put the controller on a
                # dedicated tape after the ordinary annual/daily diagnostic
                # streams rather than overwriting their hist_fincl entry.
                tape_index = reference_tape + 1
                cases[c].case_options[f'hist_nhtfrq({tape_index})'] = -1
                cases[c].case_options[f'hist_mfilt({tape_index})'] = 8760
                cases[c].case_options[f'hist_dov2xy({tape_index})'] = '.false.'
                cases[c].case_options[f'hist_type1d_pertape({tape_index})'] = "'COLS'"
                cases[c].case_options[f'hist_fincl{tape_index}'] = \
                    "'TSOI_HEATING_CONTROL'"
            enabled = str(cases[c].case_options.get(
                'use_deep_soil_heating', '')).lower()
            if enabled in ('.true.', 'true', '1', 'yes', 'on'):
                reference_case = cases[soil_heating_reference_index]
                cases[c].soil_heating_reference_case = reference_case.casename
                cases[c].case_options['soil_heating_reference_file'] = os.path.join(
                    reference_case.rundir, 'soil_temperature_reference.nc')
                cases[c].case_options['soil_heating_stream_year_first'] = \
                    startyear[soil_heating_reference_index]
                cases[c].case_options['soil_heating_stream_year_last'] = \
                    startyear[soil_heating_reference_index] + \
                    nyears[soil_heating_reference_index] - 1
                cases[c].case_options['soil_heating_model_year_align'] = startyear[c]
        if (ensemble and ensemble_multitreatment and istreatment[c] and c == ncases-1):
            cases[c].all_treatment_cases = {}
            for tc in range(ncases_pretreatment, ncases):
                if istreatment[tc] and tc in cases:
                    cases[c].all_treatment_cases[suffix[tc]] = cases[tc].casename
        if ('srcmods' in cases[c].case_options):
            cases[c].srcmods = cases[c].case_options['srcmods']
        # Other options
        cases[c].nutrients = nutrients
        cases[c].nutrient_comp = nutrient_comp
        cases[c].soil_decomp = soil_decomp
        cases[c].force_full_spinup_cycles = force_full_spinup_cycles
        cases[c].surrogate_exclude_zeros = surrogate_exclude_zeros
        cases[c].surrogate_zero_threshold = float(surrogate_zero_threshold)
        cases[c].calibration_mode = calibration_mode
        cases[c].calibration_variables = list(calibration_variables)
        cases[c].calibration_mcmc_steps = calibration_mcmc_steps
        cases[c].calibration_nwalkers = calibration_nwalkers
        cases[c].calibration_fit_error = calibration_fit_error
        cases[c].calibration_run_gsa = calibration_run_gsa
        if calibration_parameter_constraints is not None:
            cases[c].calibration_parameter_constraints = calibration_parameter_constraints
        if (use_fates):
            cases[c].fates_pft=fates_pft
            cases[c].pft_duplicates = pft_duplicates

        # Set the custom parameter files
        if ('fates_paramfile' in case_options):
            cases[c].fates_paramfile = case_options['fates_paramfile']
        if ('paramfile' in case_options):
            cases[c].paramfile = case_options['paramfile']
        if 'parameters' in cfg:
            cases[c].add_parameter = add_parameter
            cases[c].add_fates_parameter = add_fates_parameter
        if 'surface_data' in cfg:
            cases[c].add_surfdata = add_surfdata
        if 'peatland_topounits' in cfg:
            cases[c].peatland_topounit_options = cfg['peatland_topounits'].copy()

        # Get forcing information
        print('Getting forcing information')
        if ('phase2' in suffix[c]):
            # Set the starting year from the last case
            cases[c].startyear = cases[c-1].startyear+cases[c-1].run_n
        case_metdir = shuttle_inputs.get(site, metdir)
        if (istreatment[c]):
            tname = suffix[c]
            if 'metdir' in treatment_options[tname].keys():
                case_metdir = treatment_options[tname]['metdir']
        if (case_metdir != ''):
            cases[c].get_forcing(mettype=mettype, metdir=case_metdir)
        else:
            cases[c].get_forcing(mettype=mettype)

        # Set the initial data file (if depends on previous case)
        cases[c].dependcase=''
        if (depends[c] >= 0):
            cases[c].dependcase = cases[depends[c]].casename
            # Set the initial data file from the last year of the prev case
            finidat_year = startyear[depends[c]]+cases[depends[c]].run_n 
            cases[c].set_finidat_file(finidat_case=cases[depends[c]].casename, \
                  finidat_year=finidat_year)
        elif ('finidat' in cases[c].case_options and cases[c].case_options['finidat'] != ''):
            cases[c].set_finidat_file(finidat=cases[c].case_options['finidat'])

        # Set postprocessing variables (final case or treatment case)
        if (c == ncases-1 or istreatment[c]) and 'postprocessing' in cfg:
            cases[c].postproc_vars = postproc_vars
            cases[c].postproc_startyear = postproc_startyear
            cases[c].postproc_endyear = postproc_endyear
            cases[c].postproc_freq = postproc_freq
            cases[c].postproc_pfts = postproc_pfts
            cases[c].postproc_cols = postproc_cols
            cases[c].postproc_topounit = postproc_topounit
            cases[c].postproc_timeaverage = postproc_timeaverage
            cases[c].sens_plot_ntimesteps = sens_plot_ntimesteps
            # Also get the observations if requested, use postproc
            if (has_obs and site != ''):
                cases[c].obs = {}
                cases[c].obs_err = {}
                cases[c].obs_startyear = int(obs_startyear)
                cases[c].obs_endyear = int(obs_endyear)
                cases[c].obs_frequency = postproc_freq.lower()
                cases[c].nobs_vars = len(obs_vars)
                for v in obs_vars:
                    if not v in postproc_vars:
                        print('Adding observation variable to postprocessing: '+v)
                        cases[c].postproc_vars.append(v)
                    print('Getting observations for variable: '+v)
                    site_obs_dir = shuttle_inputs[site] if shuttle_enabled and obs_dir == 'shuttle' else obs_dir
                    cases[c].get_fluxnet_obs(site=site,tstep=postproc_freq,ystart=obs_startyear, \
                        yend=obs_endyear,fluxnet_var=v, myobsdir=site_obs_dir, valid_months=valid_months, \
                        time_average = postproc_timeaverage, obs_format=obs_format, \
                        error_fraction=obs_error_fraction, error_floor=obs_error_floor)
        else:
            cases[c].postproc_vars=[]
        print('Postproc_vars: '+str(cases[c].postproc_vars))
        if (use_fates):
            print('  check above postproc_vars are FATES output variables')
            print('')


        # Determine if we want a dynamic PFT file
        if (use_fates):
            cases[c].nopftdyn = True
        else:
          if ('case_options' in cfg):
            if ('pftdynfile' in cfg['case_options']):
                if cfg['case_options']['pftdynfile'] == '':
                    cases[c].nopftdyn = True
            elif ('flanduse_timeseries' in cfg['case_options']):
                if cfg['case_options']['flanduse_timeseries'] == '':
                    cases[c].nopftdyn = True
        
        # Set up the case (surface, domain and pftdata)
        print('Setting up case for site: '+site)
        cases[c].setup_case()
        if getattr(cases[c], 'make_soil_heating_reference', False):
            reference_output = os.path.join(
                cases[c].rundir, 'soil_temperature_reference.nc')
            cases[c].create_soil_temperature_reference_script(
                reference_output,
                history_tape=cases[c].soil_heating_reference_history_tape,
                columns=cases[c].soil_heating_reference_columns,
                domain_file=cases[c].case_options.get(
                    'domainfile', os.path.join(cases[c].rundir, 'domain.nc')))
        if (stop_option != 'nyears' or stop_n is not None or rest_option != 'nyears' or rest_n is not None):
            # get_forcing() may extend spinup to a complete forcing cycle.
            # Preserve that effective length unless STOP_N was explicitly set.
            actual_stop_n = cases[c].run_n if stop_n is None else stop_n
            cases[c].xmlchange('STOP_OPTION', value=str(stop_option))
            cases[c].xmlchange('STOP_N', value=str(actual_stop_n))
            if (rest_option != ''):
                cases[c].xmlchange('REST_OPTION', value=str(rest_option))
            if (rest_n is not None):
                cases[c].xmlchange('REST_N', value=str(rest_n))
        # Each logical case writes its own surface and domain data directly to
        # its run directory. Do not rely on shared files from an earlier case.
        cases[c].setup_domain_surfdata(makesurfdat=True,makedomain=True)
        # An explicit regional/global finidat is reduced only after domain.nc
        # exists, making the generated domain the authoritative cell set and
        # ordering. Restarts from dependent OLMT cases already match.
        cases[c].setup_finidat_from_domain()
        if (ensemble):
            if (site == sites[0] and c == 0):
                # Get the ensemble file from the first site and case
                cases[c].setup_ensemble(parm_list=parm_list,np_ensemble=np_ensemble,nsamples=nsamples, \
                    ensemble_file = ensemble_file, obs=cases[c].obs, obs_err=cases[c].obs_err, \
                        finidat_root=finidat_root, resubmit_years=ensemble_resubmit_years, \
                        restart_option=ensemble_restart_option, restart_n=ensemble_restart_n)
                ensemble_file = cases[c].ensemble_file
            else:
                thisfinidat_root = ''
                if (c == 0 or treatment_only):
                    thisfinidat_root = finidat_root.replace(sites[0], site)
                # Use the ensemble file for subsequent cases and sites
                cases[c].setup_ensemble(parm_list=parm_list,np_ensemble=np_ensemble,nsamples=nsamples, \
                    ensemble_file = ensemble_file, obs=cases[c].obs, obs_err=cases[c].obs_err, \
                        finidat_root=thisfinidat_root, resubmit_years=ensemble_resubmit_years, \
                        restart_option=ensemble_restart_option, restart_n=ensemble_restart_n)
        if ('20TR' in compsets[c] and not use_fates):
            # Get the dynamic PFT data
            cases[c].mask_grid = getattr(cases[0], 'mask_grid', [])          #Get the mask from the first case
            if (not cases[c].nopftdyn):
                cases[c].setup_domain_surfdata(makepftdyn=True)

        if (setup_only):
            print('setup_only=True: skipping build and submit for '+cases[c].casename)
            cases[c].create_pkl(outdir=cases[c].casedir)
            cases[c].create_pkl(outdir=cases[c].OLMTdir+'/pklfiles')
            os.chdir(scriptdir)
            continue

        # Build the case
        print('Building case')
        cases[c].build_case()
    
        # Submit the case
        print('')
        print('Submitting case: '+cases[c].casename)
        jobnum_depend=-1
        if (job_depends[c] >= 0):
            jobnum_depend = jobnum[job_depends[c]]
        if (ensemble and ensemble_multitreatment and istreatment[c] and c == ncases-1):
            treatment_depends = []
            for prev_c in range(ncases_pretreatment, c):
                if istreatment[prev_c] and int(jobnum[prev_c]) > 0:
                    treatment_depends.append(int(jobnum[prev_c]))
            if treatment_depends:
                if int(jobnum_depend) > 0:
                    jobnum_depend = [int(jobnum_depend)] + treatment_depends
                else:
                    jobnum_depend = treatment_depends
        # Set exeroot for all subsequent cases/sites so we don't have to rebuild
        if (depends[c] < 0 and site == sites[0]):
            exeroot = cases[c].exeroot

        # Determine cases_compare for postprocessing
        cases_compare = ""
        if (ensemble):
            multisite_scripts[c] = cases[c].create_multisite_script([site], scriptdir)
            jobnum[c] = cases[c].submit_case(depend=jobnum_depend, \
                ensemble=ensemble,multisite_script=multisite_scripts[c])
        else:
            if (site == sites[0]):
                # Determine comparison cases
                if len(treatments) > 0 and istreatment[c] and c == ncases-1:
                    # Last treatment case - compare with all previous treatment cases
                    treatment_cases = []
                    for prev_c in range(ncases_pretreatment, c):
                        if istreatment[prev_c]:
                            treatment_cases.append(cases[prev_c].casename)
                    if treatment_cases:
                        cases_compare = ','.join(treatment_cases)
                elif len(sites) > 1 and c == ncases-1:
                    # Last site, last case - compare with other sites for same compset
                    site_cases = []
                    for other_site in sites[:-1]:  # All sites except the last one
                        # Construct casename for this compset and other site
                        other_casename = cases[c].casename.replace(site, other_site)
                        site_cases.append(other_casename)
                    if site_cases:
                        cases_compare = ','.join(site_cases)
                if len(sites) > 1:
                    multisite_scripts[c] = cases[c].create_multisite_script(sites, scriptdir, cases_compare=cases_compare)
                else:
                    multisite_scripts[c] = ''
            if (site == sites[nsites-1]):
                jobnum[c] = cases[c].submit_case(depend=jobnum_depend, \
                    ensemble=ensemble,multisite_script=multisite_scripts[c])
                if (getattr(cases[c], 'make_soil_heating_reference', False) and
                        cases[c].noslurm):
                    # Docker/local submission is synchronous. CIME's external
                    # POSTRUN_SCRIPT redirection uses csh syntax that /bin/sh
                    # on Debian-based images rejects, so run the already
                    # generated reference script explicitly after T0 returns.
                    reference_script = os.path.join(
                        cases[c].casedir, 'create_soil_temperature_reference.sh')
                    subprocess.run([reference_script], check=True)
            else:
                #Create .pkl file for case (normally done with submission)
                cases[c].create_pkl(outdir=cases[c].casedir)
                cases[c].create_pkl(outdir=cases[c].OLMTdir+'/pklfiles')
        # Return to script directory
        os.chdir(scriptdir)

    # Generate the aggregate SPRUCE products only after every treatment case
    # has completed.  Per-case CIME postprocessing remains unchanged; this
    # optional hook assembles the cross-treatment figures and PDF.
    if auto_spruce_diagnostics and treatments and site == sites[nsites-1]:
        treatment_indices = [i for i in range(ncases) if istreatment[i]]
        treatment_jobs = [int(jobnum[i]) for i in treatment_indices
                          if int(jobnum[i]) > 0]
        base_case = cases[treatment_indices[0]].casename
        case_prefix_default = base_case.rsplit('_', 1)[0]
        diagnostics_prefix = str(spruce_diagnostics.get(
            'case_prefix', case_prefix_default))
        diagnostics_dir = str(spruce_diagnostics.get(
            'output_dir', os.path.join(runroot, 'spruce_diagnostics',
                                       diagnostics_prefix)))
        if not os.path.isabs(diagnostics_dir):
            diagnostics_dir = os.path.join(runroot, diagnostics_dir)
        diag_start = spruce_diagnostics.get('start_year', postproc_startyear)
        diag_end = spruce_diagnostics.get('end_year', postproc_endyear)
        profile_start = spruce_diagnostics.get('profile_start_year')
        profile_end = spruce_diagnostics.get('profile_end_year')
        smoke_test = bool(spruce_diagnostics.get('smoke_test', False))
        diag_script = _create_spruce_diagnostics_script(
            scriptdir, runroot, diagnostics_prefix, diagnostics_dir,
            diag_start, diag_end, profile_start, profile_end, smoke_test,
            spruce_diagnostics.get('soil_temperature_observations'),
            spruce_diagnostics.get('soil_temperature_model_start_year'),
            spruce_diagnostics.get('soil_temperature_model_end_year'),
            spruce_diagnostics.get('soil_temperature_observation_years'))

        if cases[treatment_indices[-1]].noslurm:
            print('Running aggregate SPRUCE diagnostics locally')
            subprocess.run([diag_script], check=True)
        elif treatment_jobs:
            diag_case = cases[treatment_indices[-1]]
            dep_arg = '--dependency=afterok:' + ':'.join(
                str(job) for job in treatment_jobs)
            cmd = ['sbatch', dep_arg, '--ntasks=1', '--cpus-per-task=1',
                   '--mem=32g']
            partition = diag_case.slurm_partition()
            qos = diag_case.slurm_qos()
            if partition:
                cmd += ['--partition='+partition]
            if qos:
                cmd += ['--qos='+qos]
            if diag_case.project:
                cmd += ['--account='+diag_case.project]
            cmd += ['--time='+diag_case.cime_walltime_string(), diag_script]
            result = subprocess.run(cmd, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True)
            if result.returncode != 0:
                raise RuntimeError('Failed to submit aggregate SPRUCE diagnostics:\n'+
                                   result.stdout+'\n'+result.stderr)
            match = re.search(r'(?:Submitted batch job\s+)?(\d+)',
                              result.stdout.strip())
            print('Submitted aggregate SPRUCE diagnostics job '+
                  (match.group(1) if match else result.stdout.strip()))

    # Todo: multi-site/treatment postprocessing/analysis

if __name__ == "__main__":
    main()
