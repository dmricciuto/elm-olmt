#!/usr/bin/env python
import sys,os, time
import numpy as np
import subprocess
import pickle
import model_ELM
from model_ELM.postprocess import plot_observations
import matplotlib.pyplot as plt
from optparse import OptionParser

parser = OptionParser()

parser.add_option("--case", dest="case", default="", \
                  help="Case name")
parser.add_option("--cases_compare", dest="cases_compare", default="", \
                  help="Additional cases to plot for comparison (comma-separated)")
parser.add_option("--plot_spinup", dest="spinup", default=False, \
                  action="store_true")
(options, args) = parser.parse_args()

#Post-process and plot variables (multi-case mode)

# Parse case names
case_names = [options.case]
if options.cases_compare:
    case_names.extend(options.cases_compare.split(','))

# Load all case objects
cases = {}
for case_name in case_names:
    case_name = case_name.strip()
    myfile = open('pklfiles/'+case_name+'.pkl','rb')
    cases[case_name] = pickle.load(myfile)
    myfile.close()


def _read_postproc_extra_vars(case_name):
    path = os.path.join('pklfiles', case_name + '.postproc_extra_vars.txt')
    extra_vars = []
    if os.path.exists(path):
        with open(path) as extra_file:
            for line in extra_file:
                var = line.strip().strip(',').strip('"\'')
                if var and not var.startswith('#') and var not in extra_vars:
                    extra_vars.append(var)
    return extra_vars

for case_name, case_obj in cases.items():
    extra_vars = _read_postproc_extra_vars(case_name)
    if extra_vars:
        current_vars = list(getattr(case_obj, 'postproc_vars', []))
        for var in extra_vars:
            if var not in current_vars:
                current_vars.append(var)
        case_obj.postproc_vars = current_vars
        print('Added '+str(len(extra_vars))+' sidecar postprocess variables for '+case_name)

# Use the first case as reference for processing parameters
reference_case = cases[case_names[0]]

if options.spinup:
    # Plot spinup for each case (existing functionality)
    for case_name, case_obj in cases.items():
        case_obj.plot_spinup()
else:
    # Process each variable across all cases
    for v in reference_case.postproc_vars:
        if ('_pft' in v):
            hnum = 2 #Assume pft-level output is in h2 file
            myindex = list(reference_case.postproc_pfts)
        elif ('_col' in v):
            hnum = 2 #Assume column-level output is in h2 file
            myindex = list(reference_case.postproc_cols)
        else:
            hnum = 1
            myindex = [0]
        
        # Set up processing options
        annualmean = False
        dailytomonthly = False
        meanseasonalcycle = False
        if (reference_case.postproc_freq.lower() == 'monthly'):
            dailytomonthly = True
        elif (reference_case.postproc_freq.lower() == 'annual'):
            annualmean = True
        
        # Process each index (e.g., different PFTs)
        for i in myindex:
            print(v,myindex)
            # Create a single plot for all cases
            plt.figure(figsize=(12, 6))
            
            # Process each case for this variable and index
            for case_name, case_obj in cases.items():
                # Determine if we should plot individual cases
                plot_individual = len(cases) == 1  # Only plot if single case
                
                # Process the data
                case_obj.postprocess(v, index=i, gindex=0, 
                                   startyear=case_obj.postproc_startyear, 
                                   endyear=case_obj.postproc_endyear, hnum=hnum, 
                                   dailytomonthly=dailytomonthly, annualmean=annualmean,  
                                   meanseasonalcycle=meanseasonalcycle, 
                                   xindex=0, yindex=0, plot=plot_individual)
                
                # Only create multi-case plots if we have multiple cases
                if len(cases) > 1:
                    # Get the processed data
                    var_out = v
                    if ('_pft' in v or '_col' in v):
                        var_out = var_out + str(i)
                    
                    # Plot this case's data on the combined plot
                    model_line, = plt.plot(case_obj.output['taxis'], case_obj.output[var_out],
                            label=case_name, linewidth=2)
                    plot_observations(plt.gca(), case_obj, v,
                            case_obj.output_units.get(var_out, ''),
                            label=case_name+' observations', color=model_line.get_color())

            # Only finalize and save multi-case plot if we have multiple cases
            if len(cases) > 1:
                # Format the combined plot
                units = reference_case.output_units.get(var_out, '')
                plt.ylabel(var_out+' ('+units+')' if units else var_out)
                plt.xlabel('Years')
                plt.title(f'{var_out} - Multi-Case Comparison')
                plt.legend()
                plt.grid(True, alpha=0.3)
                plt.tight_layout()
                
                # Save the combined plot
                os.system('mkdir -p '+reference_case.rundir+'/../diagnostics')
                plt.savefig(reference_case.rundir+'/../diagnostics/multicase_plot_'+var_out+'_'+
                           str(reference_case.postproc_startyear)+'-'+
                           str(reference_case.postproc_endyear)+'.png', dpi=300)
                plt.close()
                
                print(f"Created multi-case plot for {var_out}")
            else:
                # Close the figure we created but didn't use for single case
                plt.close()

    for case_name, case_obj in cases.items():
        if hasattr(case_obj, 'write_peatlands_pft_postprocessed_netcdf'):
            case_obj.write_peatlands_pft_postprocessed_netcdf(
                    startyear=case_obj.postproc_startyear,
                    endyear=case_obj.postproc_endyear)
