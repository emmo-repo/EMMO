#!/usr/bin/env python
"""Python script that generates the periodic table ontology.
"""
import os
import subprocess
import warnings
import types
from pathlib import Path

import ase

import rdflib
from rdflib import URIRef, Literal
from rdflib.namespace import RDFS, OWL, DCTERMS

from ontopy import World, get_ontology
import owlready2
from owlready2 import destroy_entity


rootdir = Path(__file__).resolve().parent.parent.parent
ttldir = rootdir / "disciplines"


def en(s):
    """Returns `s` as an English location string."""
    return owlready2.locstr(s, lang='en')


# Check rdflib version (for preferred turtle serialising)
if int(rdflib.__version__.split('.')[0]) < 5:
    raise RuntimeError('requires rdflib>=5.0.0')

# Connect to db and load emmo
#world = World(filename='periodictable.sqlite3')
world = World()
chemistry = world.get_ontology(os.path.join(ttldir, 'chemistry.ttl')).load()
#emmo_middle.sync_python_names()
version = chemistry.get_version()

# Hack:
# We have two IRIs with prefLabel "elucidation", the deprecated
# https://w3id.org/emmo#EMMO_967080e5_2f42_4eb2_a3a9_c58143e835f9
# and https://w3id.org/emmo#elucidation.
# Which of these two IRIs `onto.elucidation` refers to is
# currently arbitrary (ontopy v0.11.4).
# Delete the deprecated one.
if e := world['https://w3id.org/emmo#EMMO_967080e5_2f42_4eb2_a3a9_c58143e835f9']:
    world._del_data_triple_spod(s=e.storid)
    world._del_data_triple_spod(o=e.storid)

# Create new ontology
onto = world.get_ontology(
    f'https://w3id.org/emmo/{version}/disciplines/periodictable#'
)
onto.iri = 'https://w3id.org/emmo/disciplines/periodictable'
onto.base_iri = 'https://w3id.org/emmo#'
# Workaround: owlready2's set_base_iri() renames the ontology resource
# itself to the new base IRI ('https://w3id.org/emmo#'), which ontopy
# does not recognise when it replaces the ontology IRI on save.
# Explicitly give the ontology resource its correct IRI.
world._refactor(onto.storid, onto.iri)
onto.prefix = 'emmo'
onto.imported_ontologies.append(chemistry)
onto.sync_python_names()

# Create abox in a separate world to allow the same base IRI
abox = world.get_ontology(
    f'https://w3id.org/emmo/{version}/disciplines/periodictable-abox#'
)
abox.iri = 'https://w3id.org/emmo/disciplines/periodictable-abox'
abox.prefix = 'emmo'
abox.imported_ontologies.append(onto)
abox.sync_python_names()
# EMMO namespace for the individuals, owned by the abox ontology
# (so that the individuals are stored in the abox, not in `onto`)
abox_ns = abox.get_namespace('https://w3id.org/emmo#')


# Populate the new ontology
with onto:

    class hasAtomicNumber(owlready2.DataProperty):
        """The atomic number of an atomic element."""
        domain = [onto.Atom]
        range = [int]
        comment = [
            'This is a convenient shortcut for the conventional declaration '
            'process of assigning an atomic number to an atom subclass.'
        ]

    class hasIUPAC2016AtomicMass(owlready2.DataProperty):
        """The mass of an atomic element according to IUPAC 2016."""
        domain = [onto.Atom]
        range = [float]
        comment = [
            'This is a convenient shortcut for the measurement process '
            'process of the atomic mass reported by IUPAC2016.'
        ]
        python_name = None

    class hasChemicalSymbol(onto.hasConvention):
        """Relates an atomic element to its chemical symbol."""
        domain = [onto.Atom]
        range = [onto.ChemicalSymbol]
        python_name = None

    class isChemicalSymbolFor(onto.isConventionFor):
        """Relates a  chemical symbol to the atomic element it stands for."""
        domain = [onto.ChemicalSymbol]
        range = [onto.Atom]
        inverse_property = hasChemicalSymbol
        python_name = None

    #onto.Atom.hasChemicalSymbol.exactly(1, onto.ChemicalElement)
    elements = []
    for Z, (symbol, name, mass) in enumerate(zip(
            ase.data.chemical_symbols,
            ase.data.atomic_names,
            ase.data.atomic_masses_iupac2016)):
        if not name:
            continue  # skip Z=0

        # Workaround for wrong spelling of Darmstadtium in ASE
        if Z == 110:
            name = "Darmstadtium"

        print(Z, symbol, name, mass)

        AtomClass = types.new_class(
            name.capitalize() + 'Atom', (onto.AtomByAtomicNumber, )
        )
        AtomClass.elucidation.append(
            en('Atom subclass for %s.' % name.lower())
        )
        AtomClass.is_a.append(hasAtomicNumber.value(Z))
        AtomClass.is_a.append(hasIUPAC2016AtomicMass.value(float(mass)))

        Element = types.new_class(
            name.capitalize() + 'Symbol', (onto.ChemicalElement, )
        )
        Element.is_a.append(onto.symbolValue.value(symbol))
        Element.elucidation.append(
            en(f'The symbol that stands for the {name.lower()} atom.')
        )
        Element.is_a.append(isChemicalSymbolFor.some(AtomClass))
        elements.append((Element, symbol, name))

# Set ontology metadata
version_iri = f'https://w3id.org/emmo/{version}/disciplines/periodictable'
onto.set_version(version_iri=version_iri)

onto.metadata.abstract.append(en(
    'The periodic table domain ontology provide a simple reference '
    'implementation of all atoms in the periodic table with a few '
    'selected conventional properties.  It is ment as both an example '
    'for other domain ontologies as well as a useful assert by itself.'))
onto.metadata.title.append(en('Periodic table'))
onto.metadata.creator.append(chemistry['JesperFriis'])
onto.metadata.creator.append(chemistry["FrancescaBleken"])
onto.metadata.creator.append(chemistry["EmanueleGhedini"])
onto.metadata.publisher.append(chemistry["EMMC_ASBL"])
onto.metadata.license.append(en(
    'https://creativecommons.org/licenses/by/4.0/legalcode'))
onto.metadata.comment.append(en(
    'The EMMO requires HermiT reasoner plugin in order to visualize all '
    'inferences and class hierarchy (ctrl+R hotkey in Protege).'))
onto.metadata.comment.append(en(
    'This ontology is generated with EMMOntoPy using the script '
    '.github/scripts/periodictable.py.'))
onto.metadata.comment.append(en(
    'You can contact EMMO Authors via emmo@emmc.eu'))

# Set abox metadata
abox.set_version(
    version_iri=f'https://w3id.org/emmo/{version}/disciplines/periodictable-abox'
)
abox.metadata.abstract.append(en(
    'The periodic table abox provides chemical symbol individuals for '
    'all atomic elements in the periodic table.  Each individual is '
    'related to the corresponding atom subclass defined in the '
    'periodic table ontology.'))
abox.metadata.title.append(en('Periodic table abox'))
abox.metadata.creator.append(chemistry['JesperFriis'])
abox.metadata.creator.append(chemistry["FrancescaBleken"])
abox.metadata.creator.append(chemistry["EmanueleGhedini"])
abox.metadata.publisher.append(chemistry["EMMC_ASBL"])
abox.metadata.license.append(en(
    'https://creativecommons.org/licenses/by/4.0/legalcode'))
abox.metadata.comment.append(en(
    'This ontology is generated with EMMOntoPy using the script '
    '.github/scripts/periodictable.py.'))
abox.metadata.comment.append(en(
    'You can contact EMMO Authors via emmo@emmc.eu'))

# Synchronise Python attributes to ontology
onto.sync_attributes(
    name_policy='uuid',
    name_prefix='EMMO_',
    class_docstring='elucidation',
)
onto.dir_label = False


# After sync_attributes, add element individuals
with abox:
    with abox_ns:
        for Element, symbol, name in elements:
            element = Element(symbol)
            element.prefLabel = en(symbol)
            element.elucidation = en(
                f"Chemical symbol individual for {name.lower()}."
            )
            element.is_a.append(
                isChemicalSymbolFor.some(onto[f"{name.capitalize()}Atom"])
            )


# Hack to ensure that we import using versionURI
# FIXME: included this in sync_attributes()
d = {o.base_iri.rstrip('/#'): o.get_version(as_iri=True)
     for o in onto.imported_ontologies}
for abbrev_iri in onto.world._get_obj_triples_sp_o(
        onto.storid, owlready2.owl_imports):
    iri = onto._unabbreviate(abbrev_iri)
    version_iri = d[iri]
    onto._del_obj_triple_spo(
        onto.storid,
        owlready2.owl_imports,
        abbrev_iri)
    onto._add_obj_triple_spo(
        onto.storid,
        owlready2.owl_imports,
        onto._abbreviate(version_iri))

# Let the abox import the periodic table via its version IRI
abox._del_obj_triple_spo(abox.storid, owlready2.owl_imports, onto.storid)
abox._add_obj_triple_spo(
    abox.storid,
    owlready2.owl_imports,
    abox._abbreviate(onto.get_version(as_iri=True)),
)


# Hack: Remove python_name property
pyname = "http://www.lesfleursdunormal.fr/static/_downloads/owlready_ontology.owl#python_name"
pynameid = onto._abbreviate(pyname)
onto._del_data_triple_spod(p=pynameid)

# Save new ontology as turtle
onto.save(
    os.path.join(ttldir, 'periodictable.ttl'), format='turtle', overwrite=True
)
abox.save(
    os.path.join(ttldir, 'periodictable-abox.ttl'), format='turtle', overwrite=True,
    namespaces={'emmo': 'https://w3id.org/emmo#'},
)
