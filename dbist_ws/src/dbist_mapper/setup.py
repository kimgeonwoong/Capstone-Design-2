from setuptools import setup
import os
from glob import glob
pkg = 'dbist_mapper'
setup(
    name=pkg, version='0.1.0', packages=[pkg],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + pkg]),
        ('share/' + pkg, ['package.xml']),
        (os.path.join('share', pkg, 'launch'), glob('launch/*.py')),
        (os.path.join('share', pkg, 'config'), glob('config/*.yaml')),
    ],
    install_requires=['setuptools'], zip_safe=True,
    entry_points={'console_scripts': [
        'trash_mapper = dbist_mapper.trash_mapper_node:main',
        'ground_probe = dbist_mapper.probe:main',
    ]},
)
