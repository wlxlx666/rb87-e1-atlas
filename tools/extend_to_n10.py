"""Extend the preserved n<=8 atlas using pinned ARC 3.8.0 data and numerics.

Run in a dedicated environment with ARC-Alkali-Rydberg-Calculator==3.8.0.
Only data generation needs ARC. Existing n<=8 records remain byte-for-byte
identical as JSON values; normal site builds need only Python's standard library.
"""
import hashlib
import itertools
import json
import math
import os
from collections import Counter
from importlib.metadata import version
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
os.environ['ARC_DATA_PATH']=str(ROOT.parent/'.arc-data')
os.environ.setdefault('MPLCONFIGDIR',str(ROOT.parent/'.mplconfig'))


def extend():
    from configure_arc_cache import configure
    configure()
    from arc import Rubidium87
    from scipy.constants import c,e,epsilon_0,hbar,physical_constants
    assert version('ARC-Alkali-Rydberg-Calculator')=='3.8.0'
    path=ROOT/'src/data.json';data=json.loads(path.read_text())
    levels=[a for a in data['levels'] if a['n']<=8]
    old_ids={a['id'] for a in levels}
    old=[t for t in data['transitions'] if t['lower'] in old_ids and t['upper'] in old_ids]
    assert len(levels)==52 and len(old)==287
    baseline=json.dumps({'levels':levels,'transitions':old},ensure_ascii=False,sort_keys=True)
    existing={(t['lower'],t['upper']):t for t in old}
    wavefunctions=Rubidium87(preferQuantumDefects=True,cpp_numerov=True)
    energies=Rubidium87(preferQuantumDefects=False,cpp_numerov=True)
    letters='SPDFGHIKLM'
    ev_to_cm=physical_constants['electron volt-inverse meter relationship'][0]/100
    reference='https://arc-alkali-rydberg-calculator.readthedocs.io/en/latest/alkali_atom_data.html#arc.alkali_atom_data.Rubidium87'
    for n in [9,10]:
        for l in range(n):
            for j2 in ([1] if l==0 else [2*l-1,2*l+1]):
                tabulated=abs(energies._getSavedEnergy(n,l,j2/2))>1e-8
                energy=(energies.getEnergy(n,l,j2/2)+energies.ionisationEnergy)*ev_to_cm
                levels.append({'id':f'{n}{letters[l]}{j2}/2','n':n,'l':l,'j2':j2,'E':energy,
                    'F':list(range(abs(j2-3)//2,(j2+3)//2+1)),
                    'source':'NIST Rb I (ARC 3.8.0 bundled energies)' if tabulated else 'Model estimate (ARC 3.8.0 quantum defect / core polarization)',
                    'col':0 if l==0 else 2*l-1+int(j2>2*l),
                    'energy_reference':reference,
                    'energy_method':'ARC bundled NIST eV level converted to cm^-1' if tabulated else 'ARC Rubidium87 quantum defect; core polarization and hydrogenic corrections for l>=5',
                    'energy_uncertainty_cm_1':None})
    levels.sort(key=lambda a:(a['col'],a['n']))
    d2=next(t['dipole_matrix_element_au'] for t in old if t['lower']=='5S1/2' and t['upper']=='5P3/2')
    bohr=physical_constants['Bohr radius'][0]
    transitions=list(old);errors=[];reversals=[]
    new_count=0
    for a,b in itertools.combinations(levels,2):
        if abs(a['l']-b['l'])!=1 or abs(a['j2']-b['j2'])>2:continue
        lo,hi=sorted([a,b],key=lambda level:level['E'])
        if (lo['id'],hi['id']) in existing:continue
        delta=hi['E']-lo['E'];assert delta>0
        low=(lo['n'],lo['l'],lo['j2']/2);high=(hi['n'],hi['l'],hi['j2']/2)
        found,_,info=wavefunctions.getLiteratureDME(*low,*high)
        dipole=abs(float(wavefunctions.getReducedMatrixElementJ(*low,*high)))
        assert math.isfinite(dipole) and dipole>0
        wavelength=1e7/delta;omega=2*math.pi*c/(wavelength*1e-9)
        decay=omega**3*(e*bohr*dipole)**2/(3*math.pi*epsilon_0*hbar*c**3*(hi['j2']+1))
        frequency=wavefunctions.getTransitionFrequency(*high,*low)
        assert frequency!=0
        if frequency<0:
            arc_decay=wavefunctions.getTransitionRate(*high,*low,temperature=0)
            adjusted=arc_decay*(omega/(2*math.pi*abs(frequency)))**3
        else:
            arc_decay=wavefunctions.getTransitionRate(*low,*high,temperature=0)
            adjusted=arc_decay*(omega/(2*math.pi*abs(frequency)))**3*(lo['j2']+1)/(hi['j2']+1)
            reversals.append([lo['id'],hi['id']])
        errors.append(abs(adjusted-decay)/decay)
        estimated=any('Model' in level['source'] for level in [lo,hi])
        isotope=lambda level:('Modelled as 87Rb; not experimentally verified' if 'Model' in level['source'] else '87Rb' if 'Steck' in level['source'] else 'Natural Rb tabulation; not isotope-specific')
        grade='D — wavelength inherits model-level uncertainty' if estimated else 'C — includes unresolved 5G fine structure' if any(level['id'].startswith('5G') for level in [lo,hi]) else 'B — includes natural-Rb tabulated energy'
        t={'lower':lo['id'],'upper':hi['id'],'group':letters[min(a['l'],b['l'])]+'-'+letters[max(a['l'],b['l'])],
           'lambda_nm':wavelength,'frequency_GHz':delta*29.9792458,'delta_cm':delta,
           'quality':'estimated' if estimated else 'tabulated energies','audit_status':grade,
           'wavelength_definition':'Vacuum wavelength = 1e7 / |ΔE(cm^-1)|','isotope_note':isotope(lo)+' -> '+isotope(hi),
           'dipole_matrix_element_au':dipole,'dipole_ratio_to_D2':dipole/d2,'gamma_over_2pi_Hz':decay/(2*math.pi),
           'dipole_source_type':('literature_theory' if info[0] else 'literature_experiment') if found else 'model',
           'dipole_uncertainty_au':info[1] if found else None,
           'dipole_reference':info[3] if found else 'ARC 3.8.0 Rubidium87 model-potential / Numerov radial integration (or bundled numerical cache)',
           'dipole_reference_doi':info[4] if found else '',
           'dipole_source_comment':info[2] if found else 'No literature uncertainty; model estimate, especially for high L.',
           'rate_definition':'Vacuum spontaneous decay rate gamma(upper->lower), tabulated as gamma/2pi in Hz; T=0 K; atlas endpoint energies; no BBR; fine-structure channel',
           'arc_version':'3.8.0'}
        assert set(t)==set(old[0]),'Keep the user-modified data/export schema'
        transitions.append(t);new_count+=1
        if new_count%40==0:print(f'Computed {new_count}/394 new transitions',flush=True)
    assert len(levels)==88 and len(transitions)==681 and new_count==394
    assert len({(t['lower'],t['upper']) for t in transitions})==681
    assert max(errors)<1e-9
    out={'levels':levels,'transitions':transitions}
    path.write_text(json.dumps(out,ensure_ascii=False,allow_nan=False)+'\n')
    report={'arc_version':'3.8.0','n_max':10,'levels':len(levels),'transitions':len(transitions),
            'preserved_n8_levels':52,'preserved_n8_transitions':287,'added_levels':36,'added_transitions':new_count,
            'baseline_n8_semantic_sha256':hashlib.sha256(baseline.encode()).hexdigest(),
            'nist_energy_file_sha256':hashlib.sha256((Path(energies.dataFolder)/energies.levelDataFromNIST).read_bytes()).hexdigest(),
            'new_energy_sources':dict(Counter('model' if 'Model' in a['source'] else 'NIST' for a in levels if a['n']>8)),
            'new_dipole_sources':dict(Counter(t['dipole_source_type'] for t in transitions[287:])),
            'max_relative_error_vs_ARC_frequency_adjusted':max(errors),'energy_order_reversals_vs_arc':reversals,
            'rate_storage':'gamma_over_2pi_Hz; existing gamma convention preserved',
            'notes':['Only n=9,10 are added. All original n<=8 energy and transition records are unchanged.',
                     'New NIST energies come from ARC 3.8.0 bundled rb_NIST_level_data.ascii in eV, converted to cm^-1; natural Rb, not isotope-specific.',
                     'New levels without tabulated energies are ARC model estimates, not measured energies. No trusted uncertainty is claimed.',
                     'ARC G-state model uses equal energies for the two J components; this does not resolve their fine-structure splitting.',
                     'Frequency-adjusted rate agreement validates the calculation convention, not model accuracy.',
                     'Displayed gamma/2pi is a single fine-structure decay channel; not the total decay rate or total linewidth.']}
    (ROOT/'data/n10-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)

if __name__=='__main__':extend()
