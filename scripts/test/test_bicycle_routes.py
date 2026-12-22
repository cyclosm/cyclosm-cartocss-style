#!/usr/bin/env python3
"""Run against a development database after applying views.sql.

    PGDATABASE=osm python3 scripts/test/test_bicycle_routes.py
"""
from pathlib import Path

import psycopg2
import yaml


def test_bicycle_routes():
    project = Path(__file__).resolve().parents[2] / 'project.mml'
    layers = yaml.safe_load(project.read_text())['Layer']
    queries = {layer['id']: layer['Datasource']['table'] for layer in layers
               if layer['id'].startswith('bicycle_routes_')}

    with psycopg2.connect('') as conn, conn.cursor() as cur:
        # Rebind the installed view to a temporary copy of the line table.
        cur.execute("SELECT pg_get_viewdef('cyclosm_bicycle_routes'::regclass)")
        definition = cur.fetchone()[0]
        cur.execute('CREATE TEMP TABLE planet_osm_line (LIKE planet_osm_line)')
        cur.execute('CREATE TEMP VIEW cyclosm_bicycle_routes AS ' + definition)
        cur.execute("""
            INSERT INTO planet_osm_line (way, ref, route, tags)
            SELECT ST_MakeLine(ST_Point(id, 0), ST_Point(id, 1))::geometry(LineString, 3857),
                   id::text, route, hstore('network', network) || hstore('network:type', kind)
            FROM (VALUES
                (1, 'bicycle;foot', 'rcn;rwn', NULL),
                (2, 'foot; mtb ;hiking', 'lwn; lcn', NULL),
                (3, 'bicycle', 'nwn;ncn', NULL),
                (4, 'hiking;bicycle', 'icn', NULL),
                (5, 'mtb', NULL, NULL),
                (6, 'bicycle', 'rcn', NULL),
                (7, 'foot;bicycle', 'rwn;rcn', 'node_network'),
                (8, 'foot;horse', 'rcn;rwn', NULL),
                (9, 'bicycle_rental;notmtb', 'lcn', NULL),
                (10, 'mtb;bicycle;mtb', 'lcn;icn;lcn', NULL),
                (11, 'bicycle', 'rwn;rcn_extra', NULL),
                (12, 'foot', 'rcn;rwn', NULL)
            ) AS cases(id, route, network, kind)
        """)

        cur.execute("""
            INSERT INTO planet_osm_line (way, highway, tags)
            VALUES (ST_GeomFromText('LINESTRING(13 0, 13 1)', 3857), 'path', hstore('lcn', 'yes'))
        """)

        def rows(layer):
            sql = queries['bicycle_routes_' + layer].replace('!pixel_width!', '1')
            sql = sql.replace('!bbox!', 'ST_MakeEnvelope(0, -1, 14, 2, 3857)')
            fields = 'ST_X(ST_StartPoint(way))::int, type'
            if layer == 'labels':
                fields += ', route'
            cur.execute('SELECT ' + fields + ' FROM ' + sql + ' ORDER BY 1')
            return cur.fetchall()

        assert rows('gen0') == [(4, 'icn')]
        assert rows('gen1') == [(3, 'ncn'), (4, 'icn')]
        assert rows('gen2') == [(1, 'rcn'), (3, 'ncn'), (4, 'icn'), (6, 'rcn')]
        assert rows('bicycle_gen3') == [
            (1, 'rcn'), (3, 'ncn'), (4, 'icn'), (6, 'rcn'), (7, 'rcn'),
            (11, 'rwn;rcn_extra'), (13, 'lcn')
        ]
        assert rows('mtb_gen3') == [(2, 'lcn'), (5, 'lcn'), (10, 'lcn')]
        assert rows('labels') == [
            (1, 'rcn', 'bicycle'), (2, 'lcn', 'mtb'), (3, 'ncn', 'bicycle'),
            (4, 'icn', 'bicycle'), (5, None, 'mtb'), (6, 'rcn', 'bicycle'),
            (10, 'lcn', 'mtb'), (11, 'rwn;rcn_extra', 'bicycle')
        ]


if __name__ == '__main__':
    test_bicycle_routes()
