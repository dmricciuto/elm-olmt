from pathlib import Path
import shutil

base = Path('/projects/hpcl-cli185/proj-shared/zdr/elm-olmt')
backup = base / 'tests/experiments/SPRMOSS_PHYS512_LOWMOSS_20261112'
backup.mkdir(parents=True, exist_ok=True)
for name in ('elm_olmt.py', 'model_ELM/main.py'):
    target = backup / (name.replace('/', '__') + '.pre_lowmoss')
    if not target.exists():
        shutil.copy2(base / name, target)

p = base / 'elm_olmt.py'
s = p.read_text()
old = """    nutrients = cfg['biogeochemistry']['nutrients']
    nutrient_comp = cfg['biogeochemistry'].get('nutrient_comp','')
"""
new = """    nutrients = cfg['biogeochemistry']['nutrients']
    # Keep accelerated spinup nutrient mode explicit for calibrated CNP cases.
    ad_spinup_nutrients = cfg['biogeochemistry'].get(
        'ad_spinup_nutrients', 'CN' if nutrients == 'CNP' else nutrients)
    if ad_spinup_nutrients not in ('CN', 'CNP') and nutrients in ('CN', 'CNP'):
        raise ValueError('ad_spinup_nutrients must be CN or CNP for CN/CNP runs')
    if nutrients == 'CN' and ad_spinup_nutrients == 'CNP':
        raise ValueError('ad_spinup_nutrients cannot be CNP when final nutrients is CN')
    nutrient_comp = cfg['biogeochemistry'].get('nutrient_comp','')
"""
assert s.count(old) == 1, 'nutrients insertion point did not match'
s = s.replace(old, new)
old = """            compsets.append(compset_type+'1850'+compset_base.replace('CNP','CN'))  #ad_spinup
"""
new = """            ad_compset_base = ad_spinup_nutrients+nutrient_comp+soil_decomp+'BC'
            compsets.append(compset_type+'1850'+ad_compset_base)  # ad_spinup
"""
assert s.count(old) == 1, 'AD compset insertion point did not match'
s = s.replace(old, new)
old = """        postproc_vars = cfg['postprocessing'].get('variables', get_default_diag_vars(nutrients, use_fates))
        postproc_startyear = cfg['postprocessing'].get('startyear', def_postproc_startyear)
"""
new = """        postproc_vars = cfg['postprocessing'].get('variables', get_default_diag_vars(nutrients, use_fates))
        if postproc_vars is False:
            postproc_vars = []
        postproc_startyear = cfg['postprocessing'].get('startyear', def_postproc_startyear)
"""
assert s.count(old) == 1, 'postprocessing insertion point did not match'
s = s.replace(old, new)
p.write_text(s)

p = base / 'model_ELM/main.py'
s = p.read_text()
old = """    if ('ad_spinup' in self.casename):    #Turn on supplemental P for ad spinup
        self.customize_namelist(variable='suplphos',value=\"'ALL'\")

    #set domain file information
"""
new = """    if ('ad_spinup' in self.casename):    #Turn on supplemental P for ad spinup
        self.customize_namelist(variable='suplphos',value=\"'ALL'\")
    elif (self.nutrients == 'CNP' and
          'ED' not in self.compset and 'FATES' not in self.compset and
          'suplphos' not in self.case_options):
        self.customize_namelist(variable='suplphos',value=\"'NONE'\")

    #set domain file information
"""
assert s.count(old) == 1, 'final P insertion point did not match'
s = s.replace(old, new)
p.write_text(s)
print('Patched remote elm_olmt.py and model_ELM/main.py')
